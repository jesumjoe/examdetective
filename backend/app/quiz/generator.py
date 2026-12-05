import re
import uuid
import datetime
import random
from typing import List, Dict, Any, Optional
from pathlib import Path

from app.models.schemas import QuizQuestion, QuizResponse
from app.quiz.conceptual_model import conceptual_model
from app.utils.text_extractor import DocumentTextExtractor

STOPWORDS = {
    "which", "their", "there", "these", "those", "where", "about", "under", "after",
    "before", "during", "through", "should", "would", "could", "being", "having",
    "other", "between", "stated", "across", "because", "within", "without", "using",
    "first", "second", "third", "total", "every", "always", "almost", "either", "neither"
}

class QuizGenerator:
    """
    Analyzes student notes and study materials to dynamically generate
    interactive quizzes (MCQs, Fill-in-the-blanks, True/False).
    Powered by a trained Conceptual Machine Learning Classifier to automatically
    distinguish core academic principles from institutional boilerplate, university mottos,
    and course outcomes without relying on fragile regex.
    """

    @classmethod
    def generate_quiz_from_files(cls, file_paths: List[str]) -> QuizResponse:
        full_text_corpus = []
        source_filenames = []

        for p_str in file_paths:
            path = Path(p_str)
            if not path.exists():
                continue
            source_filenames.append(path.name)
            text = DocumentTextExtractor.extract_text(path, strip_chrome=True)
            if text:
                full_text_corpus.append(text)

        combined_text = "\n\n".join(full_text_corpus)
        if not combined_text.strip():
            combined_text = "Engineering fundamentals encompass core definitions, system architecture, operational models, and analytical methods."

        return cls._create_quiz_from_content(combined_text, source_filenames)

    @classmethod
    def _create_quiz_from_content(cls, content: str, source_filenames: List[str]) -> QuizResponse:
        # 1. Normalize line endings and whitespace
        clean_text = re.sub(r'\r\n|\r', '\n', content)
        clean_text = re.sub(r'[ \t]+', ' ', clean_text).strip()
        words = clean_text.split()
        word_count = len(words)

        # 2. Extract facts classified as purely conceptual by the ML model
        sentences = re.split(r'(?<=[.!?\n])\s+', clean_text)
        fact_candidates = cls._mine_facts(sentences)

        # Dynamic Question Count based PURELY on content density
        if len(fact_candidates) > 0:
            target_count = max(4, min(30, max(round(word_count / 160), min(len(fact_candidates), 20))))
        else:
            target_count = max(4, min(15, round(word_count / 160)))

        concept_density = "High" if word_count > 2500 else ("Moderate" if word_count > 1000 else "Standard")

        # 3. Build varied quiz questions
        quiz_questions: List[QuizQuestion] = []
        question_id = 1

        types_cycle = ["mcq", "fill_in_blank", "mcq", "true_false", "fill_in_blank"]
        type_idx = 0

        # Technical sentences for distractors
        all_sentences = [f["sentence"] for f in fact_candidates if len(f.get("sentence", "")) < 120]

        for fact in fact_candidates:
            if len(quiz_questions) >= target_count:
                break

            q_type = types_cycle[type_idx % len(types_cycle)]
            generated_q = None

            if q_type == "mcq":
                generated_q = cls._generate_mcq(question_id, fact, all_sentences)
            elif q_type == "fill_in_blank":
                generated_q = cls._generate_fill_in_blank(question_id, fact)
            elif q_type == "true_false":
                generated_q = cls._generate_true_false(question_id, fact)

            if generated_q:
                quiz_questions.append(generated_q)
                question_id += 1
                type_idx += 1

        # Fallback padding if text was sparse
        if len(quiz_questions) < target_count:
            pad_count = target_count - len(quiz_questions)
            for i in range(pad_count):
                q = cls._generate_fallback_question(question_id, i)
                quiz_questions.append(q)
                question_id += 1

        title = f"Quiz: {source_filenames[0] if source_filenames else 'Study Material'}"

        return QuizResponse(
            quiz_id=f"QUIZ-{str(uuid.uuid4())[:8].upper()}",
            title=title,
            source_files=source_filenames,
            total_questions=len(quiz_questions),
            content_word_count=word_count,
            concept_density=concept_density,
            questions=quiz_questions,
            generated_at=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

    @classmethod
    def _mine_facts(cls, sentences: List[str]) -> List[Dict[str, Any]]:
        facts = []
        seen_sentences = set()

        # Structural definition pattern (concept + copula / action)
        def_pattern = re.compile(
            r'^([A-Z0-9][A-Za-z0-9\s\-_/]+?)\s+(?:is defined as|is|are|refers to|means|consists of|provides|enables|characterizes|functions as)\s+(.*)',
            re.IGNORECASE
        )

        for s in sentences:
            # Clean leading markers
            s_clean = re.sub(r'^[●\-\*\•\d\.\)\:\s]+', '', s).strip()
            # Collapse inline bullets
            s_clean = re.sub(r'\s*[●\-\*\•]+\s*', ' ', s_clean)
            # Collapse duplicate consecutive words / phrases
            s_clean = re.sub(r'\b([A-Za-z]+(?:\s+[A-Za-z]+)?)\s+\1\b', r'\1', s_clean, flags=re.IGNORECASE)
            s_clean = re.sub(r'\s+', ' ', s_clean).strip()

            # Skip slide question titles or fragments
            if len(s_clean) < 35 or len(s_clean) > 280 or s_clean.endswith('?'):
                continue

            # Skip sentences starting with pronouns or discourse connectives
            if re.match(r'^(there|because|since|although|however|moreover|therefore|furthermore|as a result|in addition|also|which|where|when|if|that|this)\b', s_clean, re.I):
                continue

            # Model prediction: Machine Learning check if sentence is academic conceptual
            prob = conceptual_model.predict_conceptual_prob(s_clean)
            if prob < 0.50:
                # The model identified this as non-conceptual (motto, outcomes, institution, admin)
                continue

            # Extract conceptual subject
            m = def_pattern.match(s_clean)
            if m:
                concept = m.group(1).strip()
                concept = re.sub(r'^(?:also\s+)?(?:mention|state|explain|compute|determine|calculate|find|describe|list|draw|differentiate|derive|prove|evaluate|define|write|illustrate|analyze)\s+(?:the|a|an)?\s*', '', concept, flags=re.I).strip()
                tokens = concept.split()
                if len(tokens) >= 2 and tokens[0].lower() == tokens[1].lower():
                    concept = tokens[0]

                # Model prediction on the concept term itself
                if len(concept) >= 3 and len(concept) <= 45:
                    concept_prob = conceptual_model.predict_conceptual_prob(concept)
                    if concept_prob >= 0.40:
                        key = s_clean.lower()
                        if key not in seen_sentences:
                            seen_sentences.add(key)
                            facts.append({
                                "sentence": s_clean,
                                "key_concept": concept.title()
                            })

        return facts

    @classmethod
    def _generate_mcq(cls, q_id: int, fact: Dict[str, Any], all_sentences: List[str]) -> QuizQuestion:
        s = fact["sentence"]
        concept = fact["key_concept"]

        prompt = f"According to the study material, which of the following accurately describes '{concept}'?"
        correct_answer = s if len(s) < 130 else (s[:127] + "...")

        distractors = []
        other_candidates = [other for other in all_sentences if other != s and len(other) > 20]
        if len(other_candidates) >= 2:
            sampled = random.sample(other_candidates, min(2, len(other_candidates)))
            for d in sampled:
                distractors.append(d if len(d) < 130 else (d[:127] + "..."))

        if len(distractors) < 3:
            negated = s
            if " is " in negated:
                negated = negated.replace(" is ", " is not directly dependent on ", 1)
            elif " are " in negated:
                negated = negated.replace(" are ", " are never categorized under ", 1)
            elif " increases " in negated:
                negated = negated.replace(" increases ", " decreases inversely with ", 1)
            else:
                negated = f"It states that {concept} is purely an isolated empirical model without network integration."
            distractors.append(negated if len(negated) < 130 else (negated[:127] + "..."))

        while len(distractors) < 3:
            distractors.append(f"It operates strictly as a centralized single-node service without multi-tenant distribution.")

        options = [correct_answer] + distractors[:3]
        random.shuffle(options)

        return QuizQuestion(
            id=q_id,
            type="mcq",
            question=prompt,
            options=options,
            correct_answer=correct_answer,
            explanation=f"Directly verified from study material: \"{s}\"",
            concept_tag=concept
        )

    @classmethod
    def _generate_fill_in_blank(cls, q_id: int, fact: Dict[str, Any]) -> QuizQuestion:
        s = fact["sentence"]
        concept = fact["key_concept"]

        words = re.findall(r'\b[A-Za-z]{4,}\b', s)
        filtered = [
            w for w in words 
            if w.lower() not in STOPWORDS 
            and len(w) >= 4
            and conceptual_model.predict_conceptual_prob(w) >= 0.40
        ]

        target_word = filtered[0] if filtered else "system"

        blanked = re.sub(rf'\b{re.escape(target_word)}\b', '________', s, count=1, flags=re.IGNORECASE)
        question_text = f"Fill in the blank to complete the statement:\n\"{blanked}\""

        return QuizQuestion(
            id=q_id,
            type="fill_in_blank",
            question=question_text,
            options=None,
            correct_answer=target_word,
            explanation=f"The correct term is '{target_word}'. Full statement: \"{s}\"",
            concept_tag=concept
        )

    @classmethod
    def _generate_true_false(cls, q_id: int, fact: Dict[str, Any]) -> QuizQuestion:
        s = fact["sentence"]
        concept = fact["key_concept"]

        is_true = (q_id % 2 == 1)
        statement = s
        explanation = f"True. Verified in study material: \"{s}\""

        if not is_true:
            if " is " in statement:
                statement = statement.replace(" is ", " is NOT ", 1)
            elif " are " in statement:
                statement = statement.replace(" are ", " are never ", 1)
            elif " can " in statement:
                statement = statement.replace(" can ", " cannot ", 1)
            elif " centralized " in statement:
                statement = statement.replace(" centralized ", " decentralized ", 1)
            elif " decentralized " in statement:
                statement = statement.replace(" decentralized ", " strictly centralized ", 1)
            else:
                statement = f"Contrary to standard principles, {statement}"
            explanation = f"False. The study material affirms: \"{s}\""

        return QuizQuestion(
            id=q_id,
            type="true_false",
            question=f"State whether the following statement is True or False:\n\"{statement}\"",
            options=["True", "False"],
            correct_answer="True" if is_true else "False",
            explanation=explanation,
            concept_tag=concept
        )

    @classmethod
    def _generate_fallback_question(cls, q_id: int, offset: int) -> QuizQuestion:
        samples = [
            (
                "What is the core principle of cloud computing?",
                [
                    "On-demand delivery of compute resources over the Internet with pay-as-you-go pricing",
                    "Dedicated physical servers hosted on-premises without virtualization",
                    "Single-user desktop architecture without network connectivity",
                    "Manual hardware provisioning for peak load only"
                ],
                "On-demand delivery of compute resources over the Internet with pay-as-you-go pricing",
                "Cloud computing is the on-demand delivery of computing power, database storage, applications, and other IT resources via the internet.",
                "Cloud Computing"
            ),
            (
                "Which characteristic distinguishes horizontal scaling from vertical scaling?",
                [
                    "Horizontal scaling adds more instances of machines, whereas vertical scaling adds power to an existing machine",
                    "Horizontal scaling increases CPU clock speed of a single box",
                    "Vertical scaling distributes network traffic across multiple continents",
                    "Both scaling techniques require physical hardware migration"
                ],
                "Horizontal scaling adds more instances of machines, whereas vertical scaling adds power to an existing machine",
                "Horizontal scaling (scale out) means adding more machines into your pool of resources, while vertical scaling (scale up) means adding more power (CPU, RAM) to an existing machine.",
                "Scalability"
            ),
            (
                "Complete the statement:\n\"In a peer-to-peer (P2P) network, each computer acts as both a client and a ________.\"",
                None,
                "server",
                "In a P2P network, tasks or workloads are partitioned among peers who are equally privileged, equipotent participants in the application.",
                "P2P Architecture"
            )
        ]
        item = samples[offset % len(samples)]
        if item[1]:
            return QuizQuestion(
                id=q_id,
                type="mcq",
                question=item[0],
                options=item[1],
                correct_answer=item[2],
                explanation=item[3],
                concept_tag=item[4]
            )
        else:
            return QuizQuestion(
                id=q_id,
                type="fill_in_blank",
                question=item[0],
                options=None,
                correct_answer=item[2],
                explanation=item[3],
                concept_tag=item[4]
            )
