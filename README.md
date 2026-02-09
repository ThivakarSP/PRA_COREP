# PRA COREP Reporting Assistant

A Flask-based web application designed to assist with UK Prudential Regulation Authority (PRA) COREP regulatory reporting, specifically for the **Own Funds (C 01.00)** template.

## 🚀 Overview

This tool helps financial analysts and regulatory reporting teams to:
*   **Map Data:** Convert natural language capital data into structured COREP fields.
*   **Validate:** Ensure data consistency and compliance with CRR (Capital Requirements Regulation) rules.
*   **Audit:** Maintain a clear audit trail from input to regulatory reference.
*   **Retrieve:** Use RAG (Retrieval-Augmented Generation) to fetch relevant regulatory text from the PRA Rulebook and EBA instructions.

## ✨ Features

*   **Natural Language Input:** Enter capital data in flexible formats (e.g., "Share capital = £50m").
*   **Automated Mapping:** Intelligently maps inputs to specific COREP rows (e.g., Row 010, Row 030).
*   **Real-time Validation:** Checks for mathematical accuracy and logical consistency (e.g., CET1 = Paid up capital + Share premium + ...).
*   **Regulatory Knowledge Base:** Built-in RAG system to query regulatory rules.
*   **Audit Trail:** Generates a detailed log of how each field was populated and validated.

## 🛠️ Tech Stack

*   **Backend:** Python, Flask
*   **Frontend:** HTML5, CSS3
*   **Data Processing:** Custom Mapper & Validator modules
*   **Search:** RAG (Retrieval-Augmented Generation) for regulatory text

## 📂 Project Structure

```
PRA_COREP/
├── app.py                 # Main Flask application entry point
├── data/
│   ├── corep_c01_template.json  # Template definition for C 01.00
│   └── regulatory_kb.json       # Knowledge base for RAG
├── lib/
│   ├── corep_mapper.py    # Logic for mapping inputs to template fields
│   ├── rag_retriever.py   # RAG implementation for regulatory search
│   ├── validator.py       # Validation rules and logic
│   └── audit_logger.py    # Audit trail generation
├── static/
│   └── styles.css         # Frontend styling
├── templates/
│   ├── index.html         # Input form page
│   └── result.html        # Report display page
└── tests/                 # Unit tests
```

## 🚀 Getting Started

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/ThivakarSP/PRA_COREP.git
    cd PRA_COREP
    ```

2.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Run the application:**
    ```bash
    python app.py
    ```

4.  **Access the app:**
    Open your browser and navigate to `http://localhost:5000`

## 📝 Usage

1.  Enter your regulatory question or context (optional).
2.  Paste your scenario data into the text area (e.g., "Common Equity Tier 1 capital is 100 million...").
3.  Click **Generate COREP Report**.
4.  Review the populated template, validation checks, and audit trail.

## ⚠️ Disclaimer

This tool is for **demonstration and assistance purposes only**. It should not be used for actual regulatory submissions without thorough review and validation by qualified professionals.
