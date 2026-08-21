#!/bin/bash
# Move to the root directory
cd "$(dirname "$0")/.."
source venv/bin/activate
python backend/database/generate_data.py
