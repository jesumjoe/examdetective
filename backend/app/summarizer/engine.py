import datetime
import math
import re
import uuid
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Literal, Optional, Set, Tuple

from app.models.schemas import (
    SummaryConcept,
    SummaryDocumentInfo,
    SummaryResponse,
    SummarySection,
)
from app.quiz.conceptual_model import conceptual_model
from app.utils.text_extractor import DocumentTextExtractor

SUMMARY_STOPWORDS: Set[str] = {
    "a", "about", "above", "after", "again", "against", "all", "also", "am", "an",
    "and", "any", "are", "as", "at", "be", "because", "been", "before", "being",
    "below", "between", "both", "but", "by", "can", "could", "did", "do", "does",
    "doing", "down", "during", "each", "either", "few", "for", "from", "further",
    "had", "has", "have", "having", "he", "her", "here", "hers", "herself", "him",
    "himself", "his", "how", "however", "i", "if", "in", "into", "is", "it", "its",
    "itself", "just", "many", "may", "me", "might", "more", "most", "much", "must",
    "my", "myself", "no", "nor", "not", "now", "of", "off", "on", "once", "only",
    "or", "other", "our", "ours", "ourselves", "out", "over", "own", "same", "she",
    "should", "since", "so", "some", "such", "than", "that", "the", "their", "theirs",
    "them", "themselves", "then", "there", "these", "they", "this", "those", "through",
    "to", "too", "under", "until", "up", "used", "using", "very", "was", "we", "were",
    "what", "when", "where", "which", "while", "who", "whom", "why", "will", "with",
    "would", "you", "your", "yours", "yourself", "yourselves",
}

DEFINITION_PATTERN = re.compile(
    r"^([A-Z0-9][A-Za-z0-9\s\-_/()]{2,52}?)\s+"
    r"(?:is defined as|is a|is an|is the|is|are|refers to|means|represents|consists of|involves|provides|enables)\s+"
    r"(.{15,})",
    re.IGNORECASE,
)

ANALYTICAL_CUES = (
    "advantage", "disadvantage", "benefit", "challenge", "limitation", "architecture",
    "component", "mechanism", "workflow", "process", "enables", "provides", "allows",
    "ensures", "reduces", "improves", "differs", "whereas", "compared", "classification",
    "protocol", "algorithm", "principle", "theorem", "equation", "formula", "strategy",
    "pipeline", "scalability", "security", "latency", "throughput", "fault",
)

# Depth settings per mode. None means unrestricted generation scaled cleanly to full material.
MODE_CONFIG = {
    "brief": {
        "min_words": 6,
        "min_chars": 35,
        "max_chars": 400,
        "ml_threshold": 0.45,
        "overview_limit": 3,
        "takeaway_limit": 7,
        "takeaway_sim": 0.55,
        "concept_limit": 6,
        "theme_limit": 8,
        "per_topic_bullets": 4,
        "topic_sim": 0.58,
        "group_by_topics": False,
    },
    "detailed": {
        "min_words": 5,
        "min_chars": 28,
        "max_chars": 750,
        "ml_threshold": 0.32,
        "overview_limit": 8,
        "takeaway_limit": 24,
        "takeaway_sim": 0.65,
        "concept_limit": 24,
        "theme_limit": 18,
        "per_topic_bullets": 10,
        "topic_sim": 0.68,
        "group_by_topics": True,
    },
    "ultra": {
        "min_words": 4,
        "min_chars": 20,
        "max_chars": None,       # Unlimited statement length
        "ml_threshold": 0.16,    # Drops clear admin/motto chrome while keeping all technical nuance
        "overview_limit": None,  # Unlimited synthesis across all major topics & files
        "takeaway_limit": None,  # Unlimited takeaways
        "takeaway_sim": 0.80,    # Keep distinct takeaways unless nearly identical
        "concept_limit": None,   # Unlimited definitions & key concepts
        "theme_limit": None,     # Unlimited domain themes (freq >= 2)
        "per_topic_bullets": None,  # Unlimited bullets per topic section
        "topic_sim": 0.85,
        "group_by_topics": True,
    },
}


class DocumentSummarizer:
    """
    Compiles multiple study files (.pdf, .pptx, .docx, .dat, .md, .txt) into a
    unified brief, detailed, or unrestricted ultra-comprehensive study summary.
    """

    @classmethod
    def summarize_files(
        cls,
        file_paths: List[str],
        detail_level: Literal["brief", "detailed", "ultra"] = "brief",
        custom_focus: Optional[str] = None,
    ) -> SummaryResponse:
        cfg = MODE_CONFIG.get(detail_level, MODE_CONFIG["brief"])
        focus_clean = custom_focus.strip() if custom_focus and custom_focus.strip() else None
        focus_tokens = cls._content_tokens(focus_clean or "")

        doc_records = []
        all_candidates: List[Dict] = []

        for p_str in file_paths:
            path = Path(p_str)
            if not path.exists():
                continue

            pages = DocumentTextExtractor.extract_pages_or_sections(path, strip_chrome=True)
            if not pages:
                continue

            tagged_blocks: List[Tuple[str, str, str]] = []
            raw_word_count = 0
            active_heading = path.stem

            for label, txt in pages:
                raw_word_count += len(txt.split())
                page_heading = cls._detect_page_heading(txt)
                if page_heading:
                    active_heading = page_heading

                for block in cls._reconstruct_paragraphs(txt):
                    tagged_blocks.append((label, active_heading, block))

            doc_topics = cls._extract_document_headings(pages)
            doc_candidates = cls._extract_conceptual_sentences(
                tagged_blocks, filename=path.name, cfg=cfg
            )

            doc_records.append({
                "filename": path.name,
                "word_count": raw_word_count,
                "pages_count": len(pages),
                "top_topics": doc_topics if cfg["theme_limit"] is None else doc_topics[:8],
                "candidates": doc_candidates,
            })
            all_candidates.extend(doc_candidates)

        if not doc_records:
            raise ValueError("No readable text could be extracted from the selected files.")

        scored_all, top_themes = cls._score_corpus_sentences(
            all_candidates, focus_tokens, theme_limit=cfg["theme_limit"]
        )

        source_filenames = [d["filename"] for d in doc_records]
        total_words = sum(d["word_count"] for d in doc_records)
        global_ranked = sorted(scored_all, key=lambda x: x["score"], reverse=True)

        # Build sections first so overview in ultra mode scales with topic count
        sections = cls._build_compiled_sections(doc_records, scored_all, cfg)

        # Takeaways (uncapped in ultra mode)
        takeaway_limit = cfg["takeaway_limit"]
        selected_takeaways = cls._select_non_redundant(
            global_ranked, limit=takeaway_limit, sim_threshold=cfg["takeaway_sim"]
        )

        # Executive overview (uncapped multi-topic synthesis in ultra mode)
        overview_limit = cfg["overview_limit"]
        if overview_limit is None:
            overview_limit = max(10, len(sections))
        overview_candidates = cls._select_overview_sentences(
            global_ranked, source_filenames, limit=overview_limit, is_ultra=(detail_level == "ultra")
        )
        executive_overview = cls._format_overview(
            overview_candidates, source_filenames, top_themes, detail_level, focus_clean
        )

        # Key concepts & definitions (uncapped in ultra mode)
        key_concepts = cls._extract_definitions(
            scored_all, limit=cfg["concept_limit"], ml_threshold=cfg["ml_threshold"]
        )

        docs_info = [
            SummaryDocumentInfo(
                filename=d["filename"],
                word_count=d["word_count"],
                pages_or_sections=d["pages_count"],
                top_topics=d["top_topics"] if d["top_topics"] else top_themes[:4],
            )
            for d in doc_records
        ]

        title = cls._build_title(source_filenames, detail_level, focus_clean)

        return SummaryResponse(
            summary_id=f"SUM-{str(uuid.uuid4())[:8].upper()}",
            title=title,
            detail_level=detail_level,
            custom_focus=focus_clean,
            source_files=source_filenames,
            total_word_count=total_words,
            executive_overview=executive_overview,
            key_takeaways=[item["text"] for item in selected_takeaways],
            sections=sections,
            key_concepts=key_concepts,
            top_themes=top_themes,
            documents_analyzed=docs_info,
            model_engine="ExamDetective Semantic Compiler (TF-IDF + Conceptual Naive Bayes)",
            generated_at=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )

    @staticmethod
    def _reconstruct_paragraphs(page_text: str) -> List[str]:
        """
        Rejoins wrapped PDF/slide lines into coherent sentences and bullet points
        without merging distinct bullet items or headings together.
        """
        blocks: List[str] = []
        current: List[str] = []

        for raw_line in page_text.splitlines():
            line = re.sub(r"\s+", " ", raw_line).strip()
            if not line:
                if current:
                    blocks.append(" ".join(current))
                    current = []
                continue

            is_bullet = bool(re.match(r"^[●•\*\-▪▸►○]|^\d+[\.\)]\s+", line))
            if is_bullet:
                if current:
                    blocks.append(" ".join(current))
                cleaned_bullet = re.sub(r"^[●•\*\-▪▸►○\s]+", "", line).strip()
                current = [cleaned_bullet] if cleaned_bullet else []
                continue

            if current and len(current[-1]) < 48 and not current[-1].endswith((".", ",", ";", ":", "-", "and", "of", "the", "in", "for")):
                if line[0].isupper() and not current[-1].endswith(("a", "an", "to")):
                    blocks.append(" ".join(current))
                    current = [line]
                    continue

            if current and current[-1].endswith("-") and len(current[-1]) > 2:
                current[-1] = current[-1][:-1] + line
            else:
                current.append(line)

        if current:
            blocks.append(" ".join(current))

        return blocks

    @staticmethod
    def _detect_page_heading(page_text: str) -> Optional[str]:
        for raw_line in page_text.splitlines()[:4]:
            line = re.sub(r"^[●•\*\-\d\.\):\s]+", "", raw_line).strip()
            line = re.sub(r"\s+", " ", line)
            if not (4 <= len(line) <= 68):
                continue
            if line.endswith((".", ",", ";", "?")) or len(line.split()) > 9:
                continue
            if conceptual_model.is_conceptual(line, threshold=0.35):
                return line
        return None

    @classmethod
    def _extract_document_headings(cls, pages: List[Tuple[str, str]]) -> List[str]:
        headings: List[str] = []
        seen: Set[str] = set()
        for _, txt in pages:
            heading = cls._detect_page_heading(txt)
            if heading and heading.lower() not in seen:
                seen.add(heading.lower())
                headings.append(heading)
        return headings

    @classmethod
    def _extract_conceptual_sentences(
        cls, tagged_blocks: List[Tuple[str, str, str]], filename: str, cfg: Dict
    ) -> List[Dict]:
        candidates: List[Dict] = []
        min_words = cfg["min_words"]
        min_chars = cfg["min_chars"]
        max_chars = cfg["max_chars"]
        ml_threshold = cfg["ml_threshold"]

        for idx, (label, topic_heading, block) in enumerate(tagged_blocks):
            # In ultra mode keep longer unified explanations together alongside sentence splits
            parts = [block] if (max_chars is None and len(block.split()) <= 65) else re.split(r"(?<=[.!?])\s+", block)
            for part in parts:
                s = re.sub(r"^[●•\*\-○\d\.\):\s]+", "", part).strip()
                s = re.sub(r"\s*[●•\*○]+\s*", " ", s)
                s = re.sub(r"\b([A-Za-z]+(?:\s+[A-Za-z]+)?)\s+\1\b", r"\1", s, flags=re.I)
                s = re.sub(r"\s+", " ", s).strip()

                words = s.split()
                if len(words) < min_words or len(s) < min_chars:
                    continue
                if max_chars is not None and len(s) > max_chars:
                    continue
                if s.endswith("?") and len(words) < 10:
                    continue
                if sum(1 for c in s if c.isalpha()) < len(s) * 0.50 or s.isupper():
                    continue
                if conceptual_model.predict_conceptual_prob(s) < ml_threshold:
                    continue

                candidates.append({
                    "text": s,
                    "filename": filename,
                    "location": label,
                    "topic_heading": topic_heading,
                    "position": idx,
                    "tokens": cls._content_tokens(s),
                })
        return candidates

    @classmethod
    def _score_corpus_sentences(
        cls, candidates: List[Dict], focus_tokens: List[str], theme_limit: Optional[int]
    ) -> Tuple[List[Dict], List[str]]:
        if not candidates:
            return [], []

        n_docs = len(candidates)
        df: Counter[str] = Counter()
        tf_global: Counter[str] = Counter()

        for c in candidates:
            tokens = c["tokens"]
            tf_global.update(tokens)
            for tok in set(tokens):
                df[tok] += 1

        idf = {tok: math.log((n_docs + 1.0) / (freq + 1.0)) + 1.0 for tok, freq in df.items()}

        theme_scores = {
            tok: count * idf[tok]
            for tok, count in tf_global.items()
            if len(tok) >= 4 and count >= 2
        }
        sorted_themes = sorted(theme_scores.items(), key=lambda x: x[1], reverse=True)
        if theme_limit is not None:
            sorted_themes = sorted_themes[:theme_limit]
        else:
            # Keep recurring high-salience domain keywords cleanly in header pills without noisy 2-hit clutter
            top_score = sorted_themes[0][1] if sorted_themes else 0.0
            min_sig = max(18.0, top_score * 0.08)
            sorted_themes = [item for item in sorted_themes if item[1] >= min_sig][:32]

        top_themes = [
            tok.upper() if len(tok) <= 4 else tok.title()
            for tok, _ in sorted_themes
        ]

        focus_set = set(focus_tokens)
        scored: List[Dict] = []

        for c in candidates:
            tokens = c["tokens"]
            if not tokens:
                continue

            tf_sent = Counter(tokens)
            tfidf_sum = sum((tf_sent[t] / len(tokens)) * idf.get(t, 1.0) for t in tf_sent)
            word_count = len(c["text"].split())

            length_factor = 1.15 if 10 <= word_count <= 45 else 1.0
            score = tfidf_sum * length_factor

            text_low = c["text"].lower()
            if DEFINITION_PATTERN.match(c["text"]):
                score *= 1.35
            if any(cue in text_low for cue in ANALYTICAL_CUES):
                score *= 1.18

            ml_conf = conceptual_model.predict_conceptual_prob(c["text"])
            score *= (0.85 + 0.30 * ml_conf)

            if focus_set:
                overlap = len(focus_set & set(tokens))
                if overlap > 0:
                    score *= (1.0 + 0.85 * overlap)

            scored.append({**c, "score": score})

        return scored, top_themes

    @staticmethod
    def _content_tokens(text: str) -> List[str]:
        raw = re.findall(r"\b[a-zA-Z][a-zA-Z0-9\-]{2,}\b", text.lower())
        return [t for t in raw if t not in SUMMARY_STOPWORDS]

    @staticmethod
    def _jaccard_sim(tokens_a: List[str], tokens_b: List[str]) -> float:
        set_a, set_b = set(tokens_a), set(tokens_b)
        if not set_a or not set_b:
            return 0.0
        return len(set_a & set_b) / len(set_a | set_b)

    @classmethod
    def _select_non_redundant(
        cls,
        ranked_items: List[Dict],
        limit: Optional[int],
        sim_threshold: float = 0.55,
    ) -> List[Dict]:
        chosen: List[Dict] = []
        for item in ranked_items:
            if limit is not None and len(chosen) >= limit:
                break
            if any(cls._jaccard_sim(item["tokens"], prev["tokens"]) >= sim_threshold for prev in chosen):
                continue
            chosen.append(item)
        return chosen

    @classmethod
    def _select_overview_sentences(
        cls,
        ranked_items: List[Dict],
        source_files: List[str],
        limit: int,
        is_ultra: bool = False,
    ) -> List[Dict]:
        """
        Draws representative self-contained statements across all uploaded files and topics.
        """
        weak_start = re.compile(r"^(?:this|that|these|those|it|they|he|she|such|however|moreover|therefore|also)\b", re.I)
        self_contained = [it for it in ranked_items if not weak_start.match(it["text"])]
        pool = self_contained if len(self_contained) >= min(limit, 4) else ranked_items

        picked: List[Dict] = []
        seen_topics: Set[str] = set()
        sim_cutoff = 0.65 if is_ultra else 0.50

        # Pass 1: one anchor per file + topic diversity
        for fname in source_files:
            if len(picked) >= limit:
                break
            for it in pool:
                if it["filename"] != fname:
                    continue
                if not any(cls._jaccard_sim(it["tokens"], p["tokens"]) >= sim_cutoff for p in picked):
                    picked.append(it)
                    seen_topics.add(it["topic_heading"].lower())
                    break

        # Pass 2: cover distinct topic headings across the corpus
        for it in pool:
            if len(picked) >= limit:
                break
            topic_key = it["topic_heading"].lower()
            if topic_key in seen_topics and len(picked) < limit - 2:
                continue
            if it not in picked and not any(cls._jaccard_sim(it["tokens"], p["tokens"]) >= sim_cutoff for p in picked):
                picked.append(it)
                seen_topics.add(topic_key)

        # Pass 3: fill up to limit
        for it in pool:
            if len(picked) >= limit:
                break
            if it not in picked and not any(cls._jaccard_sim(it["tokens"], p["tokens"]) >= sim_cutoff for p in picked):
                picked.append(it)

        return picked

    @staticmethod
    def _format_overview(
        overview_items: List[Dict],
        source_files: List[str],
        top_themes: List[str],
        detail_level: str,
        custom_focus: Optional[str],
    ) -> str:
        file_phrase = (
            source_files[0]
            if len(source_files) == 1
            else f"{len(source_files)} study documents ({', '.join(source_files[:4])}{'...' if len(source_files) > 4 else ''})"
        )
        theme_str = ", ".join(top_themes[:7]) if top_themes else "core technical concepts"
        focus_note = f" focused on '{custom_focus}'" if custom_focus else ""

        if not overview_items:
            return f"Compiled summary of {file_phrase} covering {theme_str}{focus_note}."

        if detail_level == "ultra":
            intro = (
                f"This unrestricted Ultra compilation exhaustively synthesizes {file_phrase}{focus_note}, "
                f"mapping core domain themes ({theme_str}) across every module and topic.\n\n"
            )
            # Break long overviews into readable paragraphs of 4 sentences each
            chunks = [
                " ".join(it["text"] for it in overview_items[i : i + 4])
                for i in range(0, len(overview_items), 4)
            ]
            return intro + "\n\n".join(chunks)

        body = " ".join(it["text"] for it in overview_items)
        if detail_level == "detailed":
            return f"This compiled study guide synthesizes {file_phrase}{focus_note}, centering on {theme_str}. {body}"
        return body

    @classmethod
    def _extract_definitions(
        cls, scored_all: List[Dict], limit: Optional[int], ml_threshold: float
    ) -> List[SummaryConcept]:
        concepts: List[SummaryConcept] = []
        seen_terms: Set[str] = set()

        ordered = sorted(scored_all, key=lambda x: x["score"], reverse=True)
        for item in ordered:
            if limit is not None and len(concepts) >= limit:
                break
            m = DEFINITION_PATTERN.match(item["text"])
            if not m:
                continue

            term = re.sub(r"\s+", " ", m.group(1)).strip()
            term = re.sub(r"^(?:the|a|an)\s+", "", term, flags=re.I).strip()
            if len(term) < 3 or len(term) > 48:
                continue
            if conceptual_model.predict_conceptual_prob(term) < max(0.30, ml_threshold):
                continue

            term_key = term.lower()
            if term_key in seen_terms:
                continue
            seen_terms.add(term_key)

            concepts.append(
                SummaryConcept(
                    term=term.title() if term.islower() else term,
                    definition=item["text"],
                    source_file=item["filename"],
                )
            )
        return concepts

    @classmethod
    def _build_compiled_sections(
        cls,
        doc_records: List[Dict],
        scored_all: List[Dict],
        cfg: Dict,
    ) -> List[SummarySection]:
        by_file: Dict[str, List[Dict]] = defaultdict(list)
        for item in scored_all:
            by_file[item["filename"]].append(item)

        sections: List[SummarySection] = []
        per_topic_limit = cfg["per_topic_bullets"]
        topic_sim = cfg["topic_sim"]

        for doc in doc_records:
            fname = doc["filename"]
            doc_items = by_file.get(fname, [])
            if not doc_items:
                continue

            if cfg["group_by_topics"]:
                # Group into natural topic sub-sections preserving slide/page flow
                topic_buckets: Dict[str, List[Dict]] = {}
                topic_order: List[str] = []
                for item in sorted(doc_items, key=lambda x: x["position"]):
                    t_name = item["topic_heading"] or fname
                    if t_name not in topic_buckets:
                        topic_buckets[t_name] = []
                        topic_order.append(t_name)
                    topic_buckets[t_name].append(item)

                # Consolidate tiny 1-item adjacent buckets so sections read coherently
                merged_groups: List[Tuple[str, List[Dict]]] = []
                for t_name in topic_order:
                    items = topic_buckets[t_name]
                    if merged_groups and len(items) < 2 and len(merged_groups[-1][1]) < 6:
                        merged_groups[-1][1].extend(items)
                    else:
                        merged_groups.append((t_name, list(items)))

                for t_name, grp_items in merged_groups:
                    ranked = sorted(grp_items, key=lambda x: x["score"], reverse=True)
                    chosen = cls._select_non_redundant(ranked, limit=per_topic_limit, sim_threshold=topic_sim)
                    chosen_ordered = sorted(chosen, key=lambda x: x["position"])
                    if not chosen_ordered:
                        continue

                    narrative_count = 2 if len(chosen_ordered) > 3 else 1
                    narrative = " ".join(c["text"] for c in chosen_ordered[:narrative_count])
                    bullets = [c["text"] for c in chosen_ordered[narrative_count:]]
                    title = fname if t_name == fname else f"{t_name} ({fname})"

                    sections.append(
                        SummarySection(
                            title=title,
                            source_files=[fname],
                            summary=narrative,
                            bullet_points=bullets,
                        )
                    )
            else:
                ranked_doc = sorted(doc_items, key=lambda x: x["score"], reverse=True)
                chosen = cls._select_non_redundant(ranked_doc, limit=per_topic_limit, sim_threshold=topic_sim)
                chosen_ordered = sorted(chosen, key=lambda x: x["position"])
                if not chosen_ordered:
                    continue

                topics = doc["top_topics"]
                sec_title = f"{fname} — {topics[0]}" if topics else fname
                narrative = chosen_ordered[0]["text"]
                bullets = [c["text"] for c in chosen_ordered[1:]]

                sections.append(
                    SummarySection(
                        title=sec_title,
                        source_files=[fname],
                        summary=narrative,
                        bullet_points=bullets,
                    )
                )

        return sections

    @staticmethod
    def _build_title(
        source_files: List[str], detail_level: str, custom_focus: Optional[str]
    ) -> str:
        mode_labels = {
            "brief": "Brief Executive Summary",
            "detailed": "Detailed Study Compilation",
            "ultra": "Ultra Exhaustive Study Compilation",
        }
        mode_label = mode_labels.get(detail_level, "Compiled Summary")
        if custom_focus:
            return f"{mode_label}: {custom_focus}"
        if len(source_files) == 1:
            return f"{mode_label} — {source_files[0]}"
        return f"{mode_label} ({len(source_files)} Files Compiled)"
