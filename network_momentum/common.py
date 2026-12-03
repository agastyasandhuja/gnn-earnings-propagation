"""WRDS connection for the data pulls. Set the WRDS_USER environment variable to your WRDS username."""
import os


def connect():
    import wrds
    return wrds.Connection(wrds_username=os.environ.get("WRDS_USER", ""))
