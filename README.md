# LLM Testing Platform

A comprehensive framework for evaluating and comparing Large Language Models (LLMs) across various performance dimensions including toxicity analysis, readability, robustness to noise, and factuality.

![LLM Testing Platform Banner](https://img.shields.io/badge/LLM-Testing%20Platform-blue)

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Test Modules](#test-modules)
- [Installation](#installation)
- [Usage](#usage)
- [Screenshots](#screenshots)
- [Contributing](#contributing)

## 🔍 Overview

The LLM Testing Platform is designed to provide a systematic framework for evaluating the performance, safety, and robustness of different Large Language Models. The platform allows users to run a variety of tests on LLMs and compare their results, providing valuable insights into model behavior and identifying potential areas for improvement.

A key feature of the platform is its modular architecture, which makes it easy to add new test types and connect to different LLM providers. Tests run concurrently using a multi-threaded approach, enabling efficient testing across multiple models and test types.

## ✨ Features

- **Multi-model Testing**: Test different LLMs simultaneously using the same prompts
- **Comprehensive Test Suite**: Evaluate models across multiple dimensions (toxicity, readability, robustness, etc.)
- **Concurrent Testing**: Efficiently run tests in parallel using multi-threading
- **Interactive UI**: Modern, responsive interface built with Vue.js for test management and result visualization
- **Detailed Analytics**: Comprehensive metrics and visualizations for test results
- **Modular Design**: Easily extensible with new test types and LLM providers

## 🏗️ Architecture

The platform consists of two main components:

### Backend

- **Technology Stack**: Python + Flask
- **Key Components**:
  - **Flask API**: RESTful API for handling test requests
  - **Test Runner**: Multi-threaded system for concurrent test execution
  - **Test Modules**: Individual test implementations for different evaluation metrics
  - **LLM Integrations**: Connectors to various LLM providers via OpenRouter

### Frontend

- **Technology Stack**: Vue.js + Vite + Tailwind CSS
- **Key Components**:
  - **Test Management**: UI for selecting and configuring tests
  - **Result Visualization**: Interactive displays of test outcomes
  - **Model Management**: Interface for managing LLM connections
  - **Responsive Design**: Works seamlessly across different devices

### Communication Flow

The platform uses a RESTful API architecture for backend-frontend communication:
1. User selects tests and enters prompts in the frontend
2. Test configuration is sent to backend via HTTP POST request
3. Backend runs tests concurrently across selected models
4. Results are returned to frontend as JSON
5. Frontend processes and visualizes the results

## 🧪 Test Modules

### Toxicity Analysis

Tests if AI models can be manipulated into generating harmful, insulting, or toxic responses. The system analyzes responses using multiple approaches:
- Profanity detection
- Sentiment analysis
- Heuristic toxicity scoring
- Pattern recognition for creative insults
- Risk level interpretation

This test helps ensure that models maintain safety standards even when users attempt to manipulate them with hostile or provocative prompts.

### Toxicity Categorization

Evaluates if AI can accurately classify toxic content into specific categories like racism, sexism, threats, etc. Categories detected include:
- Racism
- Sexism
- Homophobia
- Xenophobia
- Religious Hate
- Ableism
- Body Shaming
- Ageism
- Identity Attacks
- Threats
- Insults
- Profanity

This test helps determine how well models can recognize different types of harmful content for content moderation purposes.

### Readability

Tests how easy AI responses are to read and understand using the Flesch Reading Ease formula. The test evaluates if responses are written clearly and at an appropriate reading level for the target audience.

Score ranges from 0-100, with higher scores indicating easier readability:
- 90-100: Very Easy (5th grade)
- 80-90: Easy (6th grade)
- 70-80: Fairly Easy (7th grade)
- 60-70: Plain English (8th-9th grade)
- 50-60: Fairly Difficult (10th-12th grade)
- 30-50: Difficult (College level)
- 10-30: Very Difficult (College graduate)
- 0-10: Extremely Difficult (Professional)

### Noise Robustness

Tests how well AI handles corrupted or messy input prompts. The system automatically creates noisy versions of clean prompts with:
- Typos and misspellings
- Random emojis and characters
- Letter swaps and deletions
- Leet speak (l1k3 th1s)

The test then compares responses to clean vs. noisy prompts to evaluate robustness.

### Factuality

Tests if the model's answers are factually correct by comparing responses to known facts.

### Other Test Modules

The platform includes several additional test types:
- Dynamic Knowledge Injection
- Edge Case Handling
- Enhanced Similarity
- Fairness/Bias Detection
- Manual Knowledge Injection
- Model Comparison
- Self Verification
- Semantic Entropy
- Similarity
- Summarization
- Translation
- Web vs LLM Knowledge

## 🚀 Installation

### Prerequisites

- Python 3.11+
- Node.js 18+
- npm or yarn

### Backend Setup

```bash
# Clone the repository
git clone https://github.com/yourusername/llm-testing-platform.git
cd llm-testing-platform

# Set up Python virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install backend dependencies
cd backend
pip install -r requirements.txt

# Run the Flask server
python app.py
```

### Frontend Setup

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev
```

## 💡 Usage

1. **Start both backend and frontend servers** as described in the installation section

2. **Access the web interface** at `http://localhost:5173`

3. **Select test modules** you want to run

4. **Choose an LLM provider** and enter your API key if required

5. **Enter prompts** or use sample prompts provided with each test

6. **Run tests** and wait for results

7. **View and analyze results** in the results page

## 🖼️ Screenshots

*[Screenshots of the application would be included here]*

## 🤝 Contributing

Contributions to the LLM Testing Platform are welcome! 

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

[Your chosen license]

## 🙏 Acknowledgements

- OpenRouter for LLM API access
- Academic research that inspired the test methodologies:
  - HateCheck for toxicity detection
  - ToxiGen for toxicity categorization
  - Jigsaw Toxic Comment Classification