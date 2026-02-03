from fastapi import FastAPI, Request, HTTPException, Body, UploadFile, File, Form, Query, Response
from fastapi.responses import JSONResponse, RedirectResponse, FileResponse
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
import os
import json
from datetime import datetime, timedelta, timezone
from pydantic import BaseModel
import uuid

load_dotenv()

# Local data directories
DATA_DIR = "data"
UPLOAD_DIR = "uploads"
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = FastAPI()

# Allow frontend (like React)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Local data files
DATASETS_FILE = os.path.join(DATA_DIR, "datasets.json")
CATEGORIES_FILE = os.path.join(DATA_DIR, "categories.json")
DATAFILES_FILE = os.path.join(DATA_DIR, "datafiles.json")
USERS_FILE = os.path.join(DATA_DIR, "users.json")

def load_json(file_path):
    if os.path.exists(file_path):
        with open(file_path, 'r') as f:
            return json.load(f)
    return []

def save_json(file_path, data):
    with open(file_path, 'w') as f:
        json.dump(data, f, indent=4, default=str)

def serialize_document(doc):
    if "id" in doc:
        doc["_id"] = doc["id"]
    if "created_at" in doc and isinstance(doc["created_at"], datetime):
        doc["created_at"] = doc["created_at"].isoformat()
    return doc

def serialize_user(doc):
    return {
        "_id": doc["id"],
        "name": doc["name"],
        "email": doc["email"],
        "role": doc.get("role", "Student")
    }

@app.get("/")
async def home():
    return {"message": "✅ FastAPI is running..."}

@app.get("/datasets")
async def get_datasets():
    datasets = load_json(DATASETS_FILE)
    return [serialize_document(doc) for doc in datasets]

@app.get("/categories")
async def get_categories():
    categories = load_json(CATEGORIES_FILE)
    return [serialize_document(doc) for doc in categories]

@app.get("/datafiles")
async def get_datafiles():
    datafiles = load_json(DATAFILES_FILE)
    return [serialize_document(doc) for doc in datafiles]

@app.get("/categories/by-dataset/{dataset_name}")
async def get_categories_by_dataset(dataset_name: str):
    categories = load_json(CATEGORIES_FILE)
    filtered = [doc for doc in categories if doc.get("dataset") == dataset_name]
    return [serialize_document(doc) for doc in filtered]

@app.get("/datafiles/by-dataset-and-category")
async def get_datafiles_by_dataset_and_category(dataset: str, category: str):
    datafiles = load_json(DATAFILES_FILE)
    filtered = [doc for doc in datafiles if doc.get("dataset") == dataset and doc.get("category") == category]
    return [serialize_document(doc) for doc in filtered]

@app.post("/register")
async def register_user(user: dict = Body(...)):
    users = load_json(USERS_FILE)
    if any(u["email"] == user["email"] for u in users):
        raise HTTPException(status_code=400, detail="Email already registered")

    user_data = {
        "id": str(uuid.uuid4()),
        "name": user["name"],
        "email": user["email"],
        "password": user["password"],
        "role": "Student"
    }
    users.append(user_data)
    save_json(USERS_FILE, users)
    return {"message": "User registered successfully", "user": serialize_user(user_data)}

class LoginRequest(BaseModel):
    email: str
    password: str

@app.post("/login")
async def login_user(user: LoginRequest, response: Response):
    users = load_json(USERS_FILE)
    user_in_db = next((u for u in users if u["email"] == user.email), None)

    if not user_in_db or user_in_db["password"] != user.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    response.set_cookie(
        key="session",
        value=user.email,
        httponly=True,
        samesite="Lax"
    )

    return {
        "user": {
            "name": user_in_db["name"],
            "role": user_in_db["role"],
        }
    }

@app.get("/me")
async def get_current_user(request: Request):
    email = request.cookies.get("session")

    if not email:
        raise HTTPException(status_code=401, detail="Not authenticated")

    users = load_json(USERS_FILE)
    user = next((u for u in users if u["email"] == email), None)

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    user.pop("password", None)

    return user

@app.post("/logout")
async def logout_user(response: Response):
    response.delete_cookie("session")
    return {"message": "Logged out successfully"}

@app.post("/add-dataset")
async def add_dataset(request: Request):
    data = await request.json()
    datasets = load_json(DATASETS_FILE)
    if any(d["name"] == data["name"] for d in datasets):
        raise HTTPException(status_code=400, detail="Dataset name already exists")

    dataset = {"id": str(uuid.uuid4()), "name": data["name"], "author": data["author"], "created_at": datetime.utcnow()}
    datasets.append(dataset)
    save_json(DATASETS_FILE, datasets)

    # Create local directory
    dataset_dir = os.path.join(UPLOAD_DIR, data['name'])
    os.makedirs(dataset_dir, exist_ok=True)

    return {"message": "Dataset created successfully"}

@app.post("/add-category")
async def add_category(request: Request):
    data = await request.json()
    categories = load_json(CATEGORIES_FILE)
    if any(c["name"] == data["name"] and c["dataset"] == data["dataset"] for c in categories):
        raise HTTPException(status_code=400, detail="Category already exists for this dataset")

    category = {
        "id": str(uuid.uuid4()),
        "name": data["name"],
        "dataset": data["dataset"],
        "author": data["author"],
        "created_at": datetime.utcnow()
    }
    categories.append(category)
    save_json(CATEGORIES_FILE, categories)

    # Create local directory
    category_dir = os.path.join(UPLOAD_DIR, data['dataset'], data['name'])
    os.makedirs(category_dir, exist_ok=True)

    return {"message": "Category created successfully"}

@app.post("/upload-file")
async def upload_file(
    file: UploadFile = File(...),
    dataset: str = Form(...),
    category: str = Form(...),
    author: str = Form(...)
):
    file_path = os.path.join(UPLOAD_DIR, dataset, category, file.filename)
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    with open(file_path, "wb") as f:
        f.write(await file.read())

    datafiles = load_json(DATAFILES_FILE)
    datafile = {
        "id": str(uuid.uuid4()),
        "name": file.filename,
        "dataset": dataset,
        "category": category,
        "created_at": datetime.utcnow(),
        "author": author
    }
    datafiles.append(datafile)
    save_json(DATAFILES_FILE, datafiles)

    return {"message": "File uploaded successfully"}

@app.get("/datafiles/by-author/{author_name}")
async def get_datafiles_by_author(author_name: str):
    datafiles = load_json(DATAFILES_FILE)
    filtered = [doc for doc in datafiles if doc.get("author") == author_name]
    return [serialize_document(doc) for doc in filtered]

@app.get("/datafiles/category-count/by-dataset/{dataset_name}")
async def get_file_count_per_category(dataset_name: str):
    datafiles = load_json(DATAFILES_FILE)
    counts = {}
    for doc in datafiles:
        if doc.get("dataset") == dataset_name:
            cat = doc.get("category")
            counts[cat] = counts.get(cat, 0) + 1
    result = [{"category": k, "count": v} for k, v in counts.items()]
    return result

@app.get("/datafiles/by-date-range")
async def get_datafiles_by_date_range(
    from_date: str = Query(..., alias="from"),
    to_date: str = Query(..., alias="to"),
    dataset: str = Query(None)
):
    try:
        from_dt = datetime.strptime(from_date, "%Y-%m-%d").date()
        to_dt = datetime.strptime(to_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format.")

    datafiles = load_json(DATAFILES_FILE)
    results = []
    for doc in datafiles:
        if dataset and doc.get("dataset") != dataset:
            continue
        try:
            doc_date = datetime.fromisoformat(doc["created_at"]).date()
            if from_dt <= doc_date <= to_dt:
                results.append(serialize_document(doc))
        except Exception as e:
            print(f"❌ Skipping invalid date: {doc.get('created_at')} → {e}")

    return results

@app.get("/download/{filename}")
async def download_file(filename: str, dataset: str = Query(...), category: str = Query(...)):
    file_path = os.path.join(UPLOAD_DIR, dataset, category, filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(file_path, media_type='application/octet-stream', filename=filename)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
@app.get("/stats/uploads")
async def get_upload_stats(dataset: str = Query(None), category: str = Query(None)):
    """
    Returns upload counts for today, last 7 days, last 30 days.
    Optional filters: dataset, category
    """

    # Use UTC boundaries (because you store datetime.utcnow())
    now = datetime.utcnow()

    today_start = datetime(now.year, now.month, now.day)
    week_start = now - timedelta(days=7)
    month_start = now - timedelta(days=30)

    base_filter = {}
    if dataset:
        base_filter["dataset"] = dataset
    if category:
        base_filter["category"] = category

    # Today
    today_filter = {
        **base_filter,
        "created_at": {"$gte": today_start, "$lt": now}
    }
    # Week
    week_filter = {
        **base_filter,
        "created_at": {"$gte": week_start, "$lt": now}
    }
    # Month
    month_filter = {
        **base_filter,
        "created_at": {"$gte": month_start, "$lt": now}
    }

    today_count = await datafiles_collection.count_documents(today_filter)
    week_count = await datafiles_collection.count_documents(week_filter)
    month_count = await datafiles_collection.count_documents(month_filter)

    return {
        "today": today_count,
        "week": week_count,
        "month": month_count
    }