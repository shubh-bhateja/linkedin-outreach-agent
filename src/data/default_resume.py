"""Default candidate resume pre-loaded from Shubh Bhateja's CV."""

DEFAULT_RESUME_TEXT = """Shubh Bhateja
+91 9068676630 | shubhbhateja07@gmail.com | linkedin.com/in/shubh-bhateja | github.com/shubh-bhateja

Education
University of Petroleum and Energy Studies (UPES), Dehradun (Aug 2023 – Present)
B.Tech. Computer Science and Engineering – Honors (AI/ML), CGPA: 8.93 / 10

Technical Skills
- Languages: C, C++, Java, Python
- Backend & Web Frameworks: HTML, CSS, Streamlit, FastAPI, Flask
- Cloud & Databases: MySQL, MongoDB, VectorDB, Pinecone, AWS (EC2, ECR)
- Software / Tools: Git, GitHub, Docker, MLflow, DagsHub, Excel, Unix/Linux
- AI/ML & Agentic Systems: Machine Learning, Deep Learning, LLMs, LangChain, LangGraph, RAG, Prompt Engineering
- Core CS: Data Structures & Algorithms, Computer Networks, Operating Systems, Object Oriented Programming, DBMS

Experience
1. Xebia — Summer Intern (Remote | June 2026 – July 2026)
- Deployed a low-latency RESTful service in Python/FastAPI using Pydantic data contracts to serve deterministic algorithms and prevent payload errors.
- Engineered a 3-layer engine to dynamically compute workout parameters from user metrics, featuring resilient error handling and structured HTTP responses.
- Designed an RBAC application for 5+ roles and leveraged GenAI tools to reduce documentation time by 40% while producing 15+ wireframes.

2. Indian Institute of Technology, Roorkee — Machine Learning Intern (Roorkee, India | May 2025 – July 2025)
- Constructed a robust image processing framework for a 3,500+ image dataset, utilizing HSV colour-card detection, (LAB)* white balancing, skin segmentation, and ROI extraction to generate device-independent data.
- Developed an initial image-based regression model to non-invasively predict neonatal bilirubin levels, achieving a Mean Squared Error of 2.03 against bilirubin level units.
- Independently advanced the framework by designing a multimodal CNN-MLP architecture that fused processed skin images with clinical parameters, achieving 81.33% classification accuracy.

Projects
1. NetSecure: Phishing Detection MLOps (Python, MongoDB, MLflow, FastAPI, Docker, AWS EC2, GitHub Actions)
- Architected an end-to-end MLOps pipeline automating data ingestion from MongoDB, schema validation, feature transformation, and model training, achieving a 94.2% F1-score.
- Integrated MLflow and DagsHub for experiment tracking, model evaluation, versioning, and artifact management.
- Built a FastAPI inference service with a custom prediction dashboard and automated CI/CD pipeline using GitHub Actions, Docker, AWS ECR, and EC2.

2. HR Resume Shortlisting Agent (Python, LangGraph, Groq/Llama-3.3, SentenceTransformers, Streamlit)
- Architected a 4-node LangGraph agent (JD Parser -> Profile Parser -> Scorer -> Report Generator) with typed state passing and Pydantic-validated structured outputs at every stage.
- Designed a dual-mode scoring system combining SentenceTransformer cosine-similarity as a calibration anchor with LLM-based rubric scoring in JSON mode, reducing score inflation and hallucinated evaluations.
- Implemented PII masking, prompt-injection safeguards, and LangSmith observability; built a Streamlit interface with radar-chart visualizations, human-in-the-loop override, and PDF/JSON export.

3. YouTube AI Chatbot (Python, LangChain, FAISS, RAG, Streamlit)
- Engineered an advanced RAG pipeline using Parent-Document Retrieval and Hybrid Search (BM25 + FAISS) with Flashrank reranking to minimize hallucinations.
- Integrated Faster-Whisper (int8) for offline transcription and built multi-model routing across Gemini 2.0, Grok-3, and Mistral-7B, with timestamped deep-link citations.
- Ran a metrics-driven evaluation loop using Ragas across faithfulness, answer relevancy, and context precision.

Achievements & Certifications
- LeetCode: 300+ Problems Solved
- Amazon Machine Learning Summer School (MLSS) 2026
- Oracle Cloud Infrastructure (OCI) Certified AI Foundations Associate (2025)
- National Level Hackathon Finalist – HackVerse @ Tula's Institute (2024)
- Organizing Committee – ICMLDE 3.0 (International Conference on Machine Learning & Data Engineering, 2024)
"""
