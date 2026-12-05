import re
from pathlib import Path
from typing import List, Dict, Any, Optional
from pypdf import PdfReader

class PYQParser:
    """
    Intelligent parser for Previous Year Question Papers in PDF, DAT, MD, or TXT format.
    Automatically handles binary PDF streams stored with .dat extensions.
    Extracts real questions, units, marks, subject, and course code.
    """

    @staticmethod
    def extract_text_from_pdf(pdf_path: Path) -> str:
        try:
            reader = PdfReader(str(pdf_path))
            text = []
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text.append(page_text)
            return "\n".join(text)
        except Exception as e:
            print(f"[Error] Failed to read PDF {pdf_path}: {e}")
            return ""

    @classmethod
    def parse_file(cls, file_path: Path) -> Dict[str, Any]:
        # Check magic bytes to detect PDF regardless of extension (.dat, .pdf, etc.)
        is_pdf = False
        try:
            with open(file_path, "rb") as f:
                header = f.read(10)
                if header.startswith(b"%PDF"):
                    is_pdf = True
        except Exception:
            pass

        if is_pdf or file_path.suffix.lower() == ".pdf":
            content = cls.extract_text_from_pdf(file_path)
        else:
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
            except Exception:
                with open(file_path, "rb") as f:
                    content = f.read().decode("latin-1", errors="ignore")

        return cls.parse_content(content, filename=file_path.name)

    @classmethod
    def parse_content(cls, content: str, filename: str = "") -> Dict[str, Any]:
        # 1. Subject Extraction
        sub_match = re.search(r'(?:Subject|COURSE NAME)\s*[:\t]\s*([^\n\r]+)', content, re.IGNORECASE)
        if sub_match:
            raw_sub = sub_match.group(1).replace('\t', ' ').strip()
            # Clean trailing details like TIME: 3 hours
            clean_sub = re.split(r'\b(?:TIME|DURATION|MAX|HOURS)\b', raw_sub, flags=re.I)[0].strip()
        else:
            # Fallback subject search
            sub_fallback = re.search(r'(?:Bachelor of Technology|B\.?\s*Tech)\s*[-–]\s*([A-Za-z\s]+)', content, re.I)
            clean_sub = sub_fallback.group(1).strip() if sub_fallback else "Civil Engineering"

        # 2. Course Code Extraction
        code_match = re.search(r'(?:Code|COURSE CODE)\s*[:\t]\s*([A-Z0-9]+)', content, re.IGNORECASE)
        course_code = code_match.group(1).strip() if code_match else "CE134"

        # 3. Year Extraction
        year_match = re.search(r'\b(20\d{2})\b', filename + " " + content[:500])
        year = year_match.group(1) if year_match else "Past Paper"

        # 4. Question Extraction
        questions = cls._extract_questions(content, year)

        return {
            "year": year,
            "filename": filename,
            "subject": clean_sub,
            "course_code": course_code,
            "raw_text": content,
            "questions": questions
        }

    @classmethod
    def _extract_questions(cls, content: str, year: str) -> List[Dict[str, Any]]:
        # Normalize whitespace and tabs
        text_clean = content.replace('\t', ' ')
        lines = [l.strip() for l in text_clean.split('\n') if l.strip()]

        raw_parsed = []
        curr_q = None
        curr_sub = None
        curr_buf = []

        for i, line in enumerate(lines):
            # Check for Format: '1.a. Explain ...' or '10.b Determine ...'
            m_dot = re.match(r'^(\d{1,2})\.([a-d])\.?\s*(.*)', line, re.I)
            
            # Check for Format: 'a) Text...' where a question number preceded it
            m_sub_only = re.match(r'^([a-d])\)\s*(.*)', line, re.I)
            
            # Check for Standalone number on a line followed by 'a)' on the next line
            m_num_only = re.match(r'^(\d{1,2})$', line)

            if m_dot:
                if curr_q and curr_sub and curr_buf:
                    raw_parsed.append((curr_q, curr_sub, ' '.join(curr_buf)))
                curr_q = int(m_dot.group(1))
                curr_sub = m_dot.group(2).lower()
                curr_buf = [m_dot.group(3)] if m_dot.group(3) else []
            elif m_sub_only and curr_q:
                if curr_q and curr_sub and curr_buf:
                    raw_parsed.append((curr_q, curr_sub, ' '.join(curr_buf)))
                curr_sub = m_sub_only.group(1).lower()
                curr_buf = [m_sub_only.group(2)] if m_sub_only.group(2) else []
            elif m_num_only and i + 1 < len(lines) and re.match(r'^[a-d]\)', lines[i+1], re.I):
                if curr_q and curr_sub and curr_buf:
                    raw_parsed.append((curr_q, curr_sub, ' '.join(curr_buf)))
                curr_q = int(m_num_only.group(1))
                next_line = lines[i+1]
                curr_sub = next_line[0].lower()
                curr_buf = [next_line[2:].strip()] if len(next_line) > 2 else []
            else:
                if curr_q:
                    # Ignore headers, score annotations, and boilerplate lines
                    low = line.lower()
                    if not any(k in low for k in ['revised bloom', 'rbt', 'course name', 'max. marks', 'page ', 'general instructions', 'end semester']):
                        # Clean out trailing marks like '10 1 L2', '(10)', '[10 Marks]'
                        clean = re.sub(r'\b10\s+\d\s+L\d.*', '', line)
                        clean = re.sub(r'\(\d+\)', '', clean)
                        clean = re.sub(r'\[OR\]|\(or\)', '', clean, flags=re.I)
                        if clean.strip():
                            curr_buf.append(clean.strip())

        if curr_q and curr_sub and curr_buf:
            raw_parsed.append((curr_q, curr_sub, ' '.join(curr_buf)))

        # Format questions and map to Units (1 to 5)
        formatted_questions = []
        for q_num, sub_id, text in raw_parsed:
            clean_text = text.strip()
            # If line starts with duplicate 'a)' or '1.', clean it
            clean_text = re.sub(r'^[a-d]\)\s*', '', clean_text, flags=re.I)
            if len(clean_text) < 5:
                continue

            # Unit Mapping:
            # If exam has Q1..Q10: Q1/Q2 -> Unit 1, Q3/Q4 -> Unit 2, etc.
            # If exam has Q1..Q20: Q1..Q4 -> Unit 1, Q5..Q8 -> Unit 2, Q9..Q12 -> Unit 3, Q13..Q16 -> Unit 4, Q17..Q20 -> Unit 5
            max_q = max([q[0] for q in raw_parsed], default=10)
            if max_q > 10:
                unit = min(5, ((q_num - 1) // 4) + 1)
            else:
                unit = min(5, ((q_num - 1) // 2) + 1)

            # Topic keyword tagging
            topic = cls._detect_civil_topic(clean_text)

            formatted_questions.append({
                "q_num": q_num,
                "sub_id": sub_id,
                "unit": unit,
                "marks": 10,
                "text": clean_text,
                "topic": topic,
                "blooms_level": cls._infer_blooms(clean_text),
                "year": year
            })

        return formatted_questions

    @staticmethod
    def _detect_civil_topic(text: str) -> str:
        low = text.lower()
        if any(w in low for w in ['surveying', 'survey']):
            return "Surveying & Classification"
        elif any(w in low for w in ['brick', 'masonry', 'stone']):
            return "Building Materials & Brick Masonry"
        elif any(w in low for w in ['carpet area', 'built up', 'far', 'floor area ratio']):
            return "Building Planning & FAR"
        elif any(w in low for w in ['sustainable', 'sdg', 'environment']):
            return "Sustainable Infrastructure & Environment"
        elif any(w in low for w in ['moment', 'couple', 'varignon']):
            return "Moments & Couples"
        elif any(w in low for w in ['resultant', 'concurrent', 'forces', 'force system']):
            return "Force Systems & Resultants"
        elif any(w in low for w in ['dam', 'pole', 'non concurrent']):
            return "Non-Concurrent Forces & Dam Stability"
        elif any(w in low for w in ['beam', 'reactions', 'simply supported', 'cantilever']):
            return "Beams & Support Reactions"
        elif any(w in low for w in ['cable', 'string', 'tension', 'equilibrium', 'lami']):
            return "Equilibrium & Cable Tension"
        elif any(w in low for w in ['centroid', 'center of gravity']):
            return "Centroid & Composite Sections"
        elif any(w in low for w in ['moment of inertia', 'parallel axis', 'perpendicular axis', 'radius of gyration']):
            return "Moment of Inertia"
        elif any(w in low for w in ['ladder', 'wedge', 'friction', 'impending motion']):
            return "Friction & Wedge Analysis"
        return "Mechanics & Engineering Principles"

    @staticmethod
    def _infer_blooms(text: str) -> str:
        text_lower = text.lower()
        if any(w in text_lower for w in ["define", "state", "list", "name", "what is"]):
            return "Remember"
        elif any(w in text_lower for w in ["explain", "describe", "differentiate", "compare", "discuss", "derive"]):
            return "Understand"
        elif any(w in text_lower for w in ["determine", "find", "calculate", "solve", "locate", "assess"]):
            return "Apply"
        elif any(w in text_lower for w in ["analyze", "evaluate", "prove"]):
            return "Analyze"
        return "Understand"
