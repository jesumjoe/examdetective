from typing import List, Dict, Any
from collections import defaultdict
import re

class DetectiveEngine:
    """
    Forensic analysis of Previous Year Question Papers.
    Finds:
    1. Recurrent Topics (Evergreen questions that appear every 1-2 years).
    2. Alternating/Cyclic Topics (e.g. Even years vs Odd years).
    3. Unit-wise Topic Weightage and Bloom's distribution.
    4. Probability scores for question prediction.
    """

    @classmethod
    def analyze_papers(cls, parsed_papers: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not parsed_papers:
            return {"error": "No papers provided for analysis"}

        years_sorted = sorted([p.get("year", "0") for p in parsed_papers if p.get("year") != "Unknown"])
        total_papers = len(parsed_papers)

        unit_questions = defaultdict(list)
        topic_frequency = defaultdict(int)
        blooms_counter = defaultdict(int)
        total_subquestions = 0

        for paper in parsed_papers:
            year = paper.get("year", "Unknown")
            for q in paper.get("questions", []):
                unit = q.get("unit", 1)
                for sub in q.get("sub_questions", []):
                    total_subquestions += 1
                    b_level = sub.get("blooms_level", "Understand")
                    blooms_counter[b_level] += 1

                    # Extract main concept/topics
                    text = sub.get("text", "")
                    topics = cls._extract_key_concepts(text)
                    for t in topics:
                        topic_frequency[t] += 1

                    unit_questions[unit].append({
                        "year": year,
                        "q_num": q.get("q_num"),
                        "sub_id": sub.get("sub_id"),
                        "text": text,
                        "marks": sub.get("marks", 10),
                        "blooms": b_level,
                        "topics": topics
                    })

        # Calculate Bloom's %
        blooms_percentages = {}
        if total_subquestions > 0:
            for k, v in blooms_counter.items():
                blooms_percentages[k] = round((v / total_subquestions) * 100, 1)

        # Generate Unit-wise Predictions and Rationales
        unit_predictions = {}
        for unit in range(1, 6):
            questions_in_unit = unit_questions.get(unit, [])
            unit_predictions[unit] = cls._generate_unit_insights(unit, questions_in_unit, years_sorted)

        return {
            "total_papers_analyzed": total_papers,
            "years_analyzed": years_sorted,
            "blooms_distribution": blooms_percentages,
            "top_recurring_topics": sorted(topic_frequency.items(), key=lambda x: x[1], reverse=True)[:15],
            "unit_predictions": unit_predictions
        }

    @classmethod
    def _extract_key_concepts(cls, text: str) -> List[str]:
        concepts = []
        # Cloud / Data engineering keywords
        patterns = [
            r"NIST\b", r"IaaS|PaaS|SaaS", r"CapEx|OpEx", r"Hypervisor[s]?", r"Full Virtualization",
            r"Paravirtualization", r"Docker\b", r"Container[s]?", r"Namespaces|cgroups",
            r"EC2\b", r"Auto Scaling", r"S3\b", r"EBS\b", r"EFS\b", r"VPC\b", r"Subnet[s]?",
            r"Security Group[s]?", r"NACL[s]?", r"IAM\b", r"KMS\b", r"Shared Responsibility",
            r"Kubernetes|K8s", r"Pod[s]?", r"Deployment[s]?", r"Serverless", r"Lambda\b",
            r"Terraform\b", r"Kafka\b", r"HDFS\b", r"Spark\b", r"Delta Lake", r"Iceberg",
            r"Data Lakehouse", r"Star Schema|Snowflake Schema", r"Airflow\b", r"dbt\b"
        ]
        for pat in patterns:
            if re.search(pat, text, re.IGNORECASE):
                concepts.append(pat.replace(r"\b", "").replace(r"[s]?", ""))
        return list(set(concepts))

    @classmethod
    def _generate_unit_insights(cls, unit: int, questions: List[Dict[str, Any]], years: List[str]) -> Dict[str, Any]:
        # Track topics seen in each year
        yearly_topics = defaultdict(set)
        for q in questions:
            y = q.get("year")
            for t in q.get("topics", []):
                yearly_topics[y].add(t)

        all_topics = set()
        for y_top in yearly_topics.values():
            all_topics.update(y_top)

        # High probability candidates
        high_prob = []
        for t in all_topics:
            appearance_count = sum(1 for y in years if t in yearly_topics[y])
            last_seen = max([y for y in years if t in yearly_topics[y]], default="None")
            prob = min(0.95, round(0.4 + (appearance_count / max(1, len(years))) * 0.5, 2))

            # If skipped in the latest year, boost cyclical probability
            rationale = f"Appeared in {appearance_count}/{len(years)} past papers."
            if len(years) >= 2 and last_seen != years[-1]:
                prob = min(0.95, prob + 0.15)
                rationale += f" Skipped in {years[-1]}, making it highly overdue for the upcoming exam (Cyclic Trend)."

            high_prob.append({
                "topic": t,
                "probability": prob,
                "appearance_count": appearance_count,
                "last_seen": last_seen,
                "rationale": rationale
            })

        high_prob.sort(key=lambda x: x["probability"], reverse=True)
        return {
            "unit": unit,
            "total_questions_reviewed": len(questions),
            "top_candidates": high_prob[:6]
        }

