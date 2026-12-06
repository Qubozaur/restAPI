from fastapi import FastAPI
 
from API.database import Base, engine
from API.routers import auth, users, orders

Base.metadata.create_all(engine)

app = FastAPI(
    title="Users API",
    version="1.0.0",
    description="""
User accounts with JWT authentication.

**How to log in:**
1. Register with `POST /api/v1/users`.
2. Get a token from `POST /api/v1/token` (valid for 30 minutes).
3. Send it as `Authorization: Bearer <token>`, or click **Authorize** above.
""",
    openapi_tags=[
        {"name": "auth", "description": "Logging in."},
        {"name": "users", "description": "Registering and managing user accounts."},
        {"name": "orders", "description": "Creating and managing your orders."},
    ],
)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(orders.router)


@app.get("/", include_in_schema=False)
def root():
    return {"message": "welcome"}
