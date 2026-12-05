import math
import re
from collections import defaultdict
from typing import List


class ConceptualClassifier:
    """
    A statistical Machine Learning classifier (Multinomial Naive Bayes with N-gram Language Modeling)
    trained to automatically distinguish academic, technical, and conceptual content from
    administrative, institutional, and presentation boilerplate (such as university mottos,
    mission/vision statements, course outcomes, Bloom's taxonomy levels, and slide headers).
    Uses vocabulary-scoped likelihoods to avoid out-of-vocabulary length bias on new subjects.
    """

    def __init__(self):
        self.class_counts = defaultdict(int)
        self.feature_counts = {
            "conceptual": defaultdict(int),
            "non_conceptual": defaultdict(int),
        }
        self.total_words = {
            "conceptual": 0,
            "non_conceptual": 0,
        }
        self.vocab = set()
        self._train_base_model()

    def tokenize(self, text: str) -> List[str]:
        clean = re.sub(r"[^a-zA-Z0-9\s-]", " ", text.lower())
        tokens = [t for t in clean.split() if len(t) > 1]
        bigrams = [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
        return tokens + bigrams

    def _train_base_model(self):
        """
        Trains the classifier on diverse academic/technical content vs institutional/administrative boilerplate.
        """
        non_conceptual_samples = [
            "Excellence and service is the motto of our institution.",
            "Vision and mission of Christ University.",
            "Christ deemed to be university campus Bangalore.",
            "The mission of our institution is to nurture holistic development.",
            "Christ is a nurturing ground for holistic development to make effective contribution to society.",
            "Core values include faith in God, moral uprightness and pursuit of excellence.",
            "Social responsibility and pursuit of excellence.",
            "Unit 1: Introduction to Cloud Computing.",
            "Course Outcomes and Revised Bloom Taxonomy Level L1, L2, L3, L4.",
            "CO1: Explain the fundamental principles of cloud computing infrastructure.",
            "CO2: Illustrate the functions of cloud service models and practices.",
            "CO3: Analyze the performance and security trade-offs in cloud deployments.",
            "CO4: Evaluate resource provisioning strategies and multi-tenant architectures.",
            "CO5: Design distributed scalable systems using public and hybrid clouds.",
            "Program Educational Objectives PEO1, PEO2 and Program Outcomes PO1, PO2, PO3.",
            "At the end of this course, students will be able to evaluate distributed applications.",
            "Continuous Internal Assessment CIA carries 50 marks weightage in total.",
            "Mid-term examination and end semester examination instructions for candidates.",
            "Prerequisites: Computer Architecture, Operating Systems, and Basic Networking.",
            "Prescribed textbook by Pearson Education, 2nd edition, published 2024.",
            "Reference books and web resources for further reading.",
            "Table of contents, lecture outline, recap, and session agenda.",
            "Thank you for your attention, any questions or doubts?",
            "Candidates must switch off mobile phones in the examination hall.",
            "Hall ticket, register number, and admit card must be verified by the invigilator.",
            "End of question paper. Maximum marks 100, duration 3 hours.",
            "Department of Computer Science and Engineering, School of Engineering and Technology.",
            "Faculty team, Associate Professor, Dr. Jayapandian, Dr Manohar, contact email christuniversity.in.",
            "Academic year 2026-2027, Seventh Semester Examination schedule.",
            "Copyright all rights reserved, internal circulation only, strictly confidential.",
            "Slide 1 of 45, Lecture presentation notes.",
            "Evaluation criteria, grading rubric, passing marks, and attendance policy.",
            "Here is a list of some topics in the lecture overview.",
            "Below is the course schedule and credit distribution table.",
        ]

        conceptual_samples = [
            "Computing is any activity that uses computers to manage, process, and communicate information.",
            "Cloud computing is web-based processing where shared resources, software, and information are provided on demand.",
            "Time-sharing is a technique which enables many people to use a particular computer system at the same time.",
            "Time-sharing or multitasking is a logical extension of multiprogramming in operating systems.",
            "Processor time which is shared among multiple users simultaneously is termed as time-sharing.",
            "VIP Task Manager Standard is team management software which allows tracking and reporting tasks through local networks.",
            "In a peer to peer P2P environment, every computer is a client and a server with no central master.",
            "Control is decentralized, with all computers functioning as equals in peer to peer networks.",
            "Content is dispersed among the various peer computers rather than hosted on a single server.",
            "Skype is an example of P2P usage in voice over IP telephony.",
            "In client-server computing, clients request services and the central server provides compute resources.",
            "Virtualization abstracts physical computing hardware into multiple independent virtual execution environments.",
            "A hypervisor or virtual machine monitor manages the execution of guest operating systems on physical CPUs.",
            "Infrastructure as a Service IaaS provides virtualized hardware, storage, and networking over the internet.",
            "Platform as a Service PaaS provides a runtime environment and development framework without infrastructure management.",
            "Software as a Service SaaS delivers complete applications hosted in the cloud directly to end users over HTTP.",
            "Elasticity is the ability to dynamically acquire and release computing resources based on real-time workload demand.",
            "Scalability refers to the capacity of a system to handle increasing load by adding hardware resources.",
            "Horizontal scaling adds more instances of machines into the distributed cluster.",
            "Vertical scaling increases the CPU cores, memory, or disk storage of a single physical server.",
            "Multi-tenancy allows multiple customers to securely share the same physical application infrastructure.",
            "A private cloud is provisioned for exclusive use by a single organization comprising multiple consumers.",
            "A public cloud is provisioned for open use by the general public over the public Internet.",
            "A hybrid cloud is a composition of two or more distinct cloud infrastructures bound together by standardized technology.",
            "Migrating legacy applications to cloud architectures introduces stateful versus stateless design challenges.",
            "A stateless service is unaware of previous requests or responses and relies on externalized session storage.",
            "Historically, companies fail when implementing transformational technologies because they rush engineering migration.",
            "Common migration pitfalls include lack of clear strategy, vendor lock-in, and underestimating security configuration.",
            "Chaos Monkey tests distributed resilience by intentionally terminating production instances in AWS.",
            "Data engineering is the development, implementation, and maintenance of systems taking raw data into reliable analytics pipelines.",
            "A data warehouse stores structured historical business data optimized for SQL analytical queries.",
            "A data lakehouse combines scalable low-cost object storage with ACID transactions using Iceberg or Delta Lake.",
            "Batch processing executes high-throughput transformations periodically while streaming processes real-time events via Kafka.",
            "Evaluating source systems requires checking schema evolution, late-arriving data, latency, and fault tolerance.",
            "Static equilibrium occurs when the algebraic sum of horizontal forces, vertical forces, and moments equals zero.",
            "A couple consists of two equal, opposite, and non-collinear parallel forces separated by a perpendicular distance.",
            "Varignon theorem states that the moment of a resultant force equals the sum of moments of its component forces.",
            "Friction is the resistive tangential force that opposes relative sliding motion between contacting surfaces.",
            "Shear stress is the coplanar component of force per unit cross-sectional area in structural mechanics.",
            "Bending moment at any section of a beam is the algebraic sum of the moments of all forces acting on either side.",
            "Centroid is the geometrical center of a plane area where the entire area may be assumed to be concentrated.",
            "Moment of inertia represents the second moment of area measuring resistance to rotational bending.",
            "Lami theorem applies to three coplanar concurrent forces in equilibrium.",
            "Modulus of elasticity is the ratio of unit stress to unit strain within the proportional limit of the material.",
        ]

        for s in non_conceptual_samples:
            self._train_single(s, "non_conceptual")
        for s in conceptual_samples:
            self._train_single(s, "conceptual")

    def _train_single(self, text: str, label: str):
        self.class_counts[label] += 1
        tokens = self.tokenize(text)
        for t in tokens:
            self.feature_counts[label][t] += 1
            self.total_words[label] += 1
            self.vocab.add(t)

    def predict_conceptual_prob(self, text: str) -> float:
        """
        Returns the posterior probability P(conceptual | text) using vocabulary-scoped
        Multinomial Naive Bayes so unseen domain terminology does not introduce length bias.
        """
        tokens = [t for t in self.tokenize(text) if t in self.vocab]
        if not tokens:
            # Domain terms not seen in base training are assumed academic unless admin signals match
            return 0.72

        vocab_size = len(self.vocab)
        # Academic content forms the majority of study notes once slide headers are stripped
        log_prob = {
            "conceptual": math.log(0.62),
            "non_conceptual": math.log(0.38),
        }

        for c in ("conceptual", "non_conceptual"):
            term_score = 0.0
            denom = self.total_words[c] + vocab_size
            for t in tokens:
                count = self.feature_counts[c].get(t, 0)
                term_score += math.log((count + 1.0) / denom)
            log_prob[c] += term_score

        max_log = max(log_prob.values())
        exp_c = math.exp(log_prob["conceptual"] - max_log)
        exp_nc = math.exp(log_prob["non_conceptual"] - max_log)
        return exp_c / (exp_c + exp_nc)

    def is_conceptual(self, text: str, threshold: float = 0.50) -> bool:
        """
        Returns True if the text is classified as conceptual academic material above the confidence threshold.
        """
        return self.predict_conceptual_prob(text) >= threshold


# Global singleton model
conceptual_model = ConceptualClassifier()
