# AI-HRMS | Intelligent Human Resource Management System

**An AI-Powered Recruitment and Human Resource Management Platform**

## 🚀 Overview

AI-HRMS is an intelligent Human Resource Management System designed to automate and enhance the recruitment process using Artificial Intelligence, AI Agents, and automated workflows.

The platform supports HR teams throughout the recruitment lifecycle, from candidate registration and resume screening to interview question generation and candidate evaluation.

The main goal is to reduce repetitive manual tasks, improve recruitment efficiency, and provide structured, AI-assisted insights to support HR decision-making.

## ✨ Key Features

### 1. Resume Screening
- Upload and manage candidate resumes.
- Extract and process resume information.
- Analyze candidate qualifications and skills.
- Evaluate candidate suitability for specific job positions.
- Generate screening results, including strengths, missing skills, scores, and recommendations.

### 2. AI-Powered Interview Question Generation
- Generate technical interview questions.
- Generate behavioral interview questions.
- Create follow-up questions based on interview context.
- Organize questions according to candidates and job positions.

### 3. Interview Evaluation
- Manage interview sessions and candidate answers.
- Evaluate candidate responses using AI.
- Generate structured evaluation results.
- Support consistent candidate assessment.

### 4. Automated HR Pipeline
- Connect recruitment stages through automated workflows.
- Coordinate AI-powered screening and interview processes.
- Organize recruitment tasks into modular AI components.

### 5. Candidate & Job Management
- Manage candidate profiles and contact information.
- Create and manage departments.
- Define job positions and required skills.
- Associate candidates, resumes, and screening results with job positions.

### 6. WhatsApp Integration
- Integrate WhatsApp communication into the HR workflow.
- Support candidate communication through WhatsApp integration.

## 🏗️ System Architecture

The project follows a modular Django architecture.

| Module | Responsibility |
|---|---|
| `config/` | Django project configuration and settings |
| `core/models/` | Database models and relationships |
| `core/serializers/` | API data serialization and validation |
| `core/views/` | REST API endpoints |
| `core/services/` | Business logic and service integrations |
| `core/crews/` | Specialized AI agent crews |
| `core/flows/` | AI workflow orchestration |
| `core/tools/` | LLM-related tools and utilities |
| `core/migrations/` | Database schema migrations |

## 🤖 AI Components

The project includes specialized AI components for different HR tasks:

- **Resume Screening Crew:** Supports resume analysis and candidate screening.
- **Interview Question Crew:** Generates relevant interview questions.
- **Answer Evaluation Crew:** Evaluates candidate interview answers.

These components are organized into separate modules to support maintainability and modular development.

## 🛠️ Technology Stack

- **Programming Language:** Python
- **Backend Framework:** Django
- **API Framework:** Django REST Framework
- **AI & Automation:** AI Agents and Workflow Orchestration
- **Configuration:** YAML and Environment Variables
- **Database:** Configured through Django settings
- **Integration:** WhatsApp API

## 📂 Project Structure

```text
AI-HRMS/
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── core/
│   ├── crews/
│   │   ├── answer_evaluation_crew/
│   │   ├── interview_question/
│   │   └── resume_screening/
│   │
│   ├── flows/
│   │   ├── hr_pipeline/
│   │   └── interview_evaluation/
│   │
│   ├── migrations/
│   ├── models/
│   ├── serializers/
│   ├── services/
│   ├── tools/
│   ├── views/
│   └── urls.py
│
├── example.env
├── manage.py
├── requirements.txt
└── run_pipeline.py
```

## ⚙️ Installation & Setup

### 1. Clone the Repository

```bash
git clone <REPOSITORY_URL>
cd AI-HRMS
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate the environment:

**Windows:**
```bash
.venv\Scripts\activate
```

**Linux / macOS:**
```bash
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file using `example.env` as a reference.

Add the required environment variables, API credentials, and service configurations.

**Important:** Never commit your actual `.env` file or expose API keys.

### 5. Apply Database Migrations

```bash
python manage.py migrate
```

### 6. Create an Admin Account

```bash
python manage.py createsuperuser
```

### 7. Run the Django Server

```bash
python manage.py runserver
```

### 8. Run the HR Pipeline

```bash
python run_pipeline.py
```

Refer to the project's configuration and environment variables before running AI workflows.

## 🎯 Project Objectives

- Automate recruitment and HR operations.
- Reduce manual resume screening and interview preparation.
- Improve candidate evaluation through AI-powered analysis.
- Integrate intelligent agents into real-world HR workflows.
- Provide a modular and extensible HR management platform.

## 🔒 Security & Configuration

- Sensitive credentials are managed through environment variables.
- `.env`, virtual environments, caches, and local database files are excluded from version control.
- API validation and structured error handling support reliable backend operations.

## ⚠️ Disclaimer

AI-generated screening and interview evaluation results are intended to assist HR professionals and should not replace human judgment. Final recruitment decisions should always involve human review.

## 👩‍💻 Project Status

The project includes the Django backend foundation, recruitment-related data models, REST APIs, AI agent modules, workflow components, and WhatsApp integration.

Further development and testing may be required depending on the deployment environment and external service configurations.
