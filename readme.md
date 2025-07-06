AML Money Flow Tracing API

A powerful FastAPI-based system for tracing cryptocurrency transactions and detecting suspicious money laundering patterns across multiple blockchains.

📋 Overview
This project provides a robust RESTful API for tracing the flow of funds from a given source address. It is built to handle the complexities of different blockchain structures, analyze transaction chains, and automatically identify sophisticated money laundering techniques such as layering, structuring, and circular flows.

The system is designed for performance and scalability, leveraging asynchronous processing, caching, and a modular architecture to provide actionable intelligence for compliance officers, investigators, and blockchain analysts.

✨ Key Features
Multi-Blockchain Support: A unified interface to trace transactions on different networks.
High-Performance Tracing: Built with asyncio and aiohttp for parallel processing of transaction data.
Sophisticated Pattern Detection: Identifies key AML red flags:
Rapid Layering
Amount Splitting (Structuring)
Circular Flows (Cycle Detection)
Mixer-like Behavior
Coordinated Time Clustering
RESTful API: A clean, modern API built with FastAPI, including automatic interactive documentation.
Data Visualization Ready: Endpoints to generate data compatible with visualization libraries like React Flow.
Comprehensive Reporting: Generate detailed text-based investigation reports suitable for compliance records.
Robust & Scalable: Features caching, rate limiting, connection pooling, and an async database layer.
🏗️ System Architecture
The system is composed of several decoupled components that work together to provide the tracing functionality.

Generated code
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   FastAPI       │    │ MoneyFlowTracer │    │ BlockchainClient│
│   main.py       │◄──►│ Core Engine     │◄──►│ API Interface   │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│ DatabaseManager │    │ Pattern         │    │ Rate Limiting   │
│ SQLite/Async    │    │ Detection       │    │ & Caching       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
content_copy
download
Use code with caution.
🔗 Supported Blockchains
Bitcoin (via Blockstream API)
Solana (via public JSON-RPC)
The architecture is designed to be easily extensible for other blockchains.
🚀 Getting Started
Follow these steps to set up and run the project locally.

1. Prerequisites
Python 3.9+
A virtual environment tool (e.g., venv)
2. Installation
Generated bash
# Clone the repository
git clone https://github.com/your-username/aml-crypto-tracer.git
cd aml-crypto-tracer

# Create and activate a virtual environment
python -m venv venv
source venv/bin/activate  # On Windows, use `venv\Scripts\activate`

# Install dependencies
pip install -r requirements.txt
content_copy
download
Use code with caution.
Bash
3. Configuration
The application uses environment variables for configuration. Create a .env file from the example provided.

Generated bash
cp .env.example .env
content_copy
download
Use code with caution.
Bash
Now, edit the .env file with your settings. For this project, you will need to set the SOLANA_RPC_URL.

Generated dotenv
# .env

# Database configuration (default is an async SQLite DB)
DATABASE_URL="sqlite+aiosqlite:///./aml_production.db"

# Solana JSON-RPC endpoint (public is fine, but a dedicated provider is recommended for heavy use)
SOLANA_RPC_URL="https://api.mainnet-beta.solana.com"

# Logging level (DEBUG, INFO, WARNING, ERROR)
LOG_LEVEL="INFO"
content_copy
download
Use code with caution.
Dotenv
4. Running the Application
Once configured, start the FastAPI server using Uvicorn.

Generated bash
uvicorn main:app --reload
content_copy
download
Use code with caution.
Bash
The API will be available at http://localhost:8000.

🕹️ API Usage
You can access the interactive API documentation (powered by Swagger UI) at http://localhost:8000/docs.

Example Requests
Here are a few curl examples for the key endpoints. Replace 1A1zP1e... with a real Bitcoin address for testing.

Health Check
Verify that the system is running.

Generated bash
curl -X GET "http://localhost:8000/health"
content_copy
download
Use code with caution.
Bash
Trace Money Flow (Core Endpoint)
Initiate a full money flow trace from a source address.

Generated bash
curl -X POST "http://localhost:8000/trace-money-flow?address=1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa&blockchain=bitcoin&max_depth=2" \
-H "Content-Type: application/json" \
-d '{}'
content_copy
download
Use code with caution.
Bash
Get Data for Visualization
Fetch transaction data formatted for a React Flow frontend.

Generated bash
curl -X GET "http://localhost:8000/trace-money-flow/1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa/react-flow?blockchain=bitcoin&max_depth=2"
content_copy
download
Use code with caution.
Bash
Get a Detailed Investigation Report
Generate a text-based report for compliance purposes.

Generated bash
curl -X GET "http://localhost:8000/trace-money-flow/1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa/report?blockchain=bitcoin&max_depth=2"
content_copy
download
Use code with caution.
Bash
📁 Project Structure
The codebase is organized into logical modules to ensure separation of concerns.

Generated code
.
├── core/                   # Core business logic
│   ├── blockchain_client.py  # Interface for blockchain APIs
│   ├── money_flow_tracer.py  # Main analysis engine
│   └── database.py           # Async database management
├── .env.example            # Example environment variables
├── main.py                 # FastAPI application and endpoints
├── requirements.txt        # Python dependencies
└── README.md               # This file
content_copy
download
Use code with caution.
📖 Full Documentation
For a complete guide to every function, class, and module in this project, please see the Complete Function Documentation.

🤝 Contributing
Contributions are welcome! If you have suggestions for improvements or want to add support for a new blockchain, please follow these steps:

Fork the repository.
Create a new feature branch (git checkout -b feature/add-new-chain).
Make your changes and commit them (git commit -m 'feat: Add support for X chain').
Push to the branch (git push origin feature/add-new-chain).
Create a new Pull Request.
📄 License
This project is licensed under the MIT License. See the LICENSE file for details.
