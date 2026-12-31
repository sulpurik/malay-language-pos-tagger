
# Malay Language POS Tagger System

<p align="center">
  <img src="static/images/mlp-logo.png" width="180" alt="Malay Language POS Tagger Logo">
</p>

<h3 align="center">AI-Powered Malay Language Part-of-Speech Tagging System</h3>

<p align="center">
  A web-based application for automated grammatical and morphological analysis of Malay text using Artificial Intelligence.
</p>

---

## 1. Project Overview

The **Malay Language POS Tagger System** is an AI-powered web application developed to perform automated Part-of-Speech (POS) tagging and morphological classification for the Malay language.

The system analyses Malay sentences by identifying individual words and assigning appropriate grammatical categories based on Malay language rules and contextual understanding.

By integrating Large Language Models (LLMs), the application supports automated linguistic analysis and provides users with an interactive platform to examine Malay sentence structures.

The system also incorporates a Malay language lexicon and MySQL database to support lexical data management.

---

## 2. Project Objectives

- To develop an automated POS tagging system specifically for the Malay language.
- To identify and classify grammatical categories based on Malay language structures.
- To perform morphological classification of Malay words.
- To integrate AI models for contextual Malay language analysis.
- To provide an interactive and user-friendly web application for Malay POS tagging.

---

## 3. Key Features

- **AI-Powered POS Tagging:** Automatically identifies and classifies grammatical categories in Malay sentences.
- **Morphological Classification:** Classifies words into Kata Tunggal, Kata Terbitan, Kata Ganda and Kata Majmuk.
- **Multiple AI Provider Integration:** Supports Groq, Gemini, OpenAI and OpenRouter.
- **Malay Language Lexicon:** Integrates Malay lexical datasets to support linguistic analysis.
- **User Authentication:** Provides user registration and login functionality.
- **Database Integration:** Uses MySQL for database management and lexical data storage.
- **Interactive Web Interface:** Provides an accessible platform for users to perform Malay language analysis.
- **API Key Security:** Implements encryption mechanisms for protecting stored API credentials.

---

## 4. Technologies Used

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Web Framework | Flask |
| Frontend | HTML, CSS, JavaScript |
| AI Integration | Groq API, Gemini API, OpenAI API, OpenRouter |
| Database | MySQL |
| Data Processing | CSV |
| Authentication | Flask-Login, Werkzeug |
| API Security | Python Cryptography (Fernet) |
| Development Environment | Visual Studio Code |
| Version Control | Git, GitHub |

---

## 5. System Architecture

The system consists of several main components that work together to perform Malay language POS tagging.

### Main Processing Flow

The Malay Language POS Tagger System follows a structured processing flow to analyse Malay text and generate POS tagging results.

1. **User Input:** Users enter or submit Malay text through the web application.

2. **Text Processing:** The system receives and processes the submitted text before performing linguistic analysis.

3. **AI Provider Selection:** Users can select an available AI provider, such as Groq, Gemini, OpenAI or OpenRouter, for the tagging process.

4. **POS Tagging:** The selected AI model analyses the text and assigns grammatical categories to each token based on Malay language rules and context.

5. **Morphological Classification:** Each token is classified according to its morphological structure, including Kata Tunggal, Kata Terbitan, Kata Ganda and Kata Majmuk.

6. **Result Processing:** The system processes the generated tagging output for presentation.

7. **Result Display:** The POS tagging and morphological classification results are displayed through the web interface.

---

## 6. How to Run

Start the Flask application from the project directory:

```bash
python app.py
```

Open the application using the local URL configured by the Flask application.

**Note:** Ensure that the required environment variables and MySQL database are configured before running the application.

---

## 7. System Screenshots

### Home Page

<p align="center">
  <img width="1353" height="642" alt="image" src="https://github.com/user-attachments/assets/3860ff06-900d-4711-a92c-3c783287dea4" />
</p>

### User Authentication

<p align="center">
  <img width="1348" height="631" alt="image" src="https://github.com/user-attachments/assets/674d846c-7bd0-468a-8bbe-b5aad930fbe7" />
</p>

### Dashboard

<p align="center">
  <img width="1352" height="631" alt="image" src="https://github.com/user-attachments/assets/a6d2ffae-bc81-44e2-9215-b4762537edfc" />
</p>

### AI Provider Configuration

<p align="center">
  <img width="1353" height="636" alt="image" src="https://github.com/user-attachments/assets/50eb4f92-2b39-4754-bcd6-6eee1c62db4e" />
</p>

### POS Tagging Interface

<p align="center">
  <img width="1350" height="619" alt="image" src="https://github.com/user-attachments/assets/8e92ba43-be42-4aa3-94f5-b4e9ecd4077c" />
</p>

### Tagging Results

<p align="center">
  <img width="1356" height="635" alt="image" src="https://github.com/user-attachments/assets/2c5e4c14-a674-4e07-b932-6954337575f0" />
</p>


---

## 8. Developer Information

**Developer:** Nurin Alyssa

**Project:** Final Year Project (FYP)

**Project Title:** Malay Language POS Tagger System

**Field:** Artificial Intelligence and Natural Language Processing (NLP)

**GitHub Repository:** [Malay Language POS Tagger System](https://github.com/sulpurik/malay-language-pos-tagger)

---

<p align="center">
  <i>Developed as part of an undergraduate Final Year Project focusing on Artificial Intelligence and Natural Language Processing for the Malay language.</i>
</p>
