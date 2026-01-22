import sys
import os

try:
    from main import app
    print("Import Successful: FastAPI app initialized.")
except ImportError as e:
    print(f"Import Error: {e}")
    # Verify paths
    print(f"Current Path: {os.getcwd()}")
    print(f"Sys Path: {sys.path}")
except Exception as e:
    print(f"General Error: {e}")
