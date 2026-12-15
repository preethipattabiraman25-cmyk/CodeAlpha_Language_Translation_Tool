# Language Translation Tool

## Project Overview
The Language Translation Tool is a web-based application developed using Python and Flask. It allows users to translate text from one language to another through a simple and user-friendly interface.

Users can enter text, select the source and target languages, and view the translated result.

## Features
- Translate text between multiple languages.
- Select source and target languages.
- Simple and user-friendly interface.
- Copy translated text.
- Swap source and target languages.
- Error handling for translation requests.

## Technologies Used
- Python
- Flask
- HTML
- CSS
- JavaScript
- Translation service/API

## Project Structure

```text
Language_Translation_Tool/
│
├── app.py
├── translator.py
├── requirements.txt
├── README.md
│
├── templates/
│   └── index.html
│
└── static/
    ├── style.css
    └── script.js
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
```

### 2. Navigate to the Project Folder

```bash
cd Language_Translation_Tool
```

### 3. Create a Virtual Environment

```bash
python -m venv .venv
```

### 4. Activate the Virtual Environment

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

## Run the Application

```bash
python app.py
```

Open your browser and visit:

http://127.0.0.1:5000

## How It Works
1. Enter the text you want to translate.
2. Select the source language.
3. Select the target language.
4. Click the Translate button.
5. View and copy the translated result.

## Learning Outcomes
- Learned Python web application development.
- Practiced Flask framework.
- Understood how translation services work.
- Improved HTML, CSS and JavaScript skills.
- Learned to handle API requests and errors.

## Internship
Developed as part of the CodeAlpha Artificial Intelligence Internship.

## Acknowledgement
Thanks to CodeAlpha for providing the opportunity to work on this project.
