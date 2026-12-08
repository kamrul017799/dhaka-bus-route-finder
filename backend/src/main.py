from fastapi import FastAPI

app = FastAPI(
    title="Dhaka Bus Route Finder API",
    description="Find buses, transfers and fares between stops in Dhaka.",
    version="0.1.0",
)


@app.get("/api/health", tags=["Health"])
def health_check():
    """Simple check that the server is running."""
    return {"status": "ok", "message": "Dhaka Bus Route Finder API is running"}