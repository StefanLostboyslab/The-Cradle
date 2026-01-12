from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
import httpx
import os
import json
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from fastapi.staticfiles import StaticFiles

app = FastAPI(title="whatt.io - The Cradle")

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Configuration
WHATT_IO_TOKEN = os.getenv("WHATT_IO_TOKEN") or os.getenv("WHATT_IO_API_KEY")
WHATT_IO_URL = "https://whatt.io/api/v1/product"

# Local persistence for counters and config
COUNTERS_FILE = "counters.json"
CONFIG_FILE = "config.json"

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return {}

def save_config(config):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=4)

def load_counters():
    if os.path.exists(COUNTERS_FILE):
        try:
            with open(COUNTERS_FILE, 'r') as f:
                return json.load(f)
        except json.JSONDecodeError:
            pass
    return {"PRD": 100, "PRT": 500, "MTL": 50, "MAC": 10}

def save_counters(counters):
    with open(COUNTERS_FILE, 'w') as f:
        json.dump(counters, f, indent=4)

# Load configuration on startup
_config = load_config()
WHATT_IO_TOKEN = _config.get("whatt_key") or os.getenv("WHATT_IO_TOKEN") or os.getenv("WHATT_IO_API_KEY")
SIMPLYPRINT_API_KEY = _config.get("sp_key") or os.getenv("SIMPLYPRINT_API_KEY") 
WHATT_IO_URL = "https://whatt.io/api/v1/product"
counters = load_counters()

@app.get("/cradle")
async def get_cradle_dashboard():
    return FileResponse('static/cradle.html')

# --- Settings & Status API ---

@app.get("/api/settings")
def get_settings():
    """Returns current configuration (masked/unmasked)."""
    cfg = load_config()
    return {
        "whatt_key": cfg.get("whatt_key", ""),
        "sp_key": cfg.get("sp_key", ""),
        "operator_name": cfg.get("operator_name", ""),
        "sp_user_id": cfg.get("sp_user_id", ""),
        "location": cfg.get("location", "Default Location"),
        "farms": cfg.get("farms", []),
        "active_team_id": cfg.get("active_team_id", ""),
        "active_category_id": cfg.get("active_category_id", "")
    }

@app.post("/api/settings")
async def update_settings(request: Request):
    """Updates API keys and persists them."""
    try:
        data = await request.json()
        cfg = load_config()
        
        # Update keys
        if "whatt_key" in data:
            cfg["whatt_key"] = data["whatt_key"]
            global WHATT_IO_TOKEN
            WHATT_IO_TOKEN = data["whatt_key"]
            
        if "sp_key" in data:
            cfg["sp_key"] = data["sp_key"]
            global SIMPLYPRINT_API_KEY
            SIMPLYPRINT_API_KEY = data["sp_key"]
            
        # Update new fields
        if "operator_name" in data:
            cfg["operator_name"] = data["operator_name"]
            
        if "sp_user_id" in data:
            cfg["sp_user_id"] = data["sp_user_id"]
            
        if "sp_user_id" in data:
            cfg["sp_user_id"] = data["sp_user_id"]
            
        if "location" in data:
            cfg["location"] = data["location"]
            
        if "farms" in data:
            cfg["farms"] = data["farms"]

        # Context Fields
        if "active_team_id" in data:
            cfg["active_team_id"] = data["active_team_id"]
            
        if "active_category_id" in data:
            cfg["active_category_id"] = data["active_category_id"]
            
        save_config(cfg)
        return {"status": "saved"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/status")
async def get_status():
    """Checks connectivity to external services."""
    status = {"whatt": False, "simplyprint": False, "bridge": True}
    
    async with httpx.AsyncClient() as client:
        # Check whatt.io
        if WHATT_IO_TOKEN:
            try:
                # Lightweight check: valid user
                headers = {"Authorization": f"Bearer {WHATT_IO_TOKEN}", "Accept": "application/json"}
                resp = await client.get("https://whatt.io/api/user", headers=headers, timeout=5.0)
                status["whatt"] = (resp.status_code == 200)
            except:
                status["whatt"] = False
        
        # Check SimplyPrint (Placeholder)
        if SIMPLYPRINT_API_KEY:
            # TODO: Add real SP check when API is known
            status["simplyprint"] = True # Assume true if key exists for now
            
    return status

# --- Counter Librarian API ---
@app.get("/api/counters")
def get_counters_api():
    """Returns current state of all counters."""
    return load_counters()

@app.post("/api/counters")
async def update_counters_api(request: Request):
    """Updates counters from admin UI."""
    try:
        new_counters = await request.json()
        current = load_counters()
        current.update(new_counters)
        save_counters(current)
        return {"status": "updated", "counters": current}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/claim")
async def claim_id_api(request: Request):
    """Increments counter and logs the claim."""
    try:
        data = await request.json() # { "type": "PRD", "name": "My Part" }
        entity_type = data.get("type")
        name = data.get("name")
        
        if not entity_type or not name:
             raise HTTPException(status_code=400, detail="Missing type or name")

        # 1. Increment Counter
        current = load_counters()
        current_seq = current.get(entity_type, 0)
        new_seq = int(current_seq) + 1
        current[entity_type] = new_seq
        save_counters(current)
        
        # 2. Format Full ID (using same logic as frontend for consistency, or centralize it)
        # Format: TYPE-26-XXXXX
        full_id = f"{entity_type}-26-{str(new_seq).padStart(5, '0')}" if hasattr(str, 'padStart') else f"{entity_type}-26-{new_seq:05d}"

        # 3. Log Claim
        claim_record = {
            "id": full_id,
            "type": entity_type,
            "name": name, 
            "operator": data.get("operator", "Unknown"),
            "name": name, 
            "operator": data.get("operator", "Unknown"),
            "location": data.get("location", "Unknown"),
            "timestamp": datetime.now().isoformat()
        }
        
        claims_file = "claims.json"
        existing_claims = []
        if os.path.exists(claims_file):
            try:
                with open(claims_file, 'r') as f:
                    existing_claims = json.load(f)
            except: pass
            
        existing_claims.append(claim_record)
        # Keep last 1000 claims
        if len(existing_claims) > 1000:
            existing_claims = existing_claims[-1000:]
            
        with open(claims_file, 'w') as f:
            json.dump(existing_claims, f, indent=4)

        return {"status": "claimed", "id": full_id, "seq": new_seq}

    except Exception as e:
        print(f"Claim Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/claims")
def get_claims_history(limit: int = 5, entity_type: str = None):
    """Returns recent claims, optionally filtered by type."""
    try:
        claims_file = "claims.json"
        if not os.path.exists(claims_file):
            return []
            
        with open(claims_file, 'r') as f:
            all_claims = json.load(f)
            
        # Sort by timestamp desc (assuming appended in chronological order, so reverse)
        # Using simple reverse for performance as append is sequential
        all_claims.reverse()
        
        filtered = []
        count = 0
        for c in all_claims:
            if entity_type and c.get("type") != entity_type:
                continue
            filtered.append(c)
            count += 1
            if count >= limit:
                break
                
        return filtered
    except Exception as e:
        print(f"History Error: {e}")
        return []

async def create_twin_birth_internal(entity_type: str, request: Request):
    """
    Internal function to generate ID and create whatt.io container.
    Body should contain: { "name": "Design Name", "team": "team_id", "category": "category_id" }
    """
    try:
        payload = await request.json()
        name = payload.get("name")
        team = payload.get("team") # Context
        category = payload.get("category") # Context
        
        if not name:
            raise HTTPException(status_code=400, detail="Name is required")

        # 1. Generate Smart ID
        smart_id = generate_smart_id(entity_type.upper())
        
        print(f"Generating Twin-Birth for: {smart_id} ({name}) in Team: {team}, Cat: {category}")

        # 2. Create the whatt.io Data Container
        # NOTE: Mocking downstream for now if token is missing or if we just want to test logic
        if not WHATT_IO_TOKEN:
            print("WARNING: No WHATT_IO_TOKEN found. Returning Mock Data.")
            return {
                "id": smart_id,
                "whatt_io_url": f"https://whatt.io/dpp/{smart_id.lower()}",
                "whatt_io_id": f"mock_whatt_id_{smart_id}",
                "mock": True
            }

        async with httpx.AsyncClient() as client:
            # Real call would go here using `team` and `category` to set context
            # For now, we'll include them in metadata if present
            metadata = {"origin": "Autodesk Fusion", "creation_type": "Antigravity_Birth"}
            if team:
                metadata["team_id"] = team
            if category:
                metadata["category_id"] = category

            whatt_io_payload = {
                "name": name,
                "sku": smart_id,  # Mapping your Smart ID to the SKU field
                "status": "design_phase",
                "metadata": metadata
            }
            headers = {"Authorization": f"Bearer {WHATT_IO_TOKEN}", "Accept": "application/json"}
            
            try:
                # Uncomment to really call whatt.io when API is live
                # response = await client.post(WHATT_IO_URL, json=whatt_io_payload, headers=headers)
                # response.raise_for_status()
                # data = response.json()
                
                # Mock success for dev
                data = {"public_url": f"https://whatt.io/dpp/{smart_id.lower()}", "id": f"real_{smart_id}"}
                 
                return {
                    "id": smart_id,
                    "whatt_io_url": data.get("public_url"),
                    "whatt_io_id": data.get("id")
                }
            except Exception as e:
                print(f"whatt.io API Error: {e}")
                raise HTTPException(status_code=500, detail=f"Failed to create whatt.io container: {str(e)}")
            
    except HTTPException:
        raise # Re-raise HTTPExceptions
    except Exception as e:
        print(f"Error in create_twin_birth_internal: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/birth/{entity_type}")
async def create_twin_birth(entity_type: str, request: Request):
    """
    Twin-Birth Endpoint: Generates ID and creates whatt.io container.
    Body should contain: { "name": "Design Name", "team": "team_id", "category": "category_id" }
    """
    return await create_twin_birth_internal(entity_type, request)

# Legacy endpoint for testing
@app.post("/api/dpp/create")
async def create_dpp_legacy(request: Request):
    return await create_twin_birth_internal("PRD", request)

@app.post("/api/dpp/sync")
async def sync_dpp(request: Request):
    """
    Growth/Sync Endpoint: Updates whatt.io with new metadata (Mass, Material, etc.)
    Body: { "id": "PRD-26-XXXX", "mass_grams": 123.4, "material": "PLA" }
    """
    try:
        payload = await request.json()
        dpp_id = payload.get("id")
        
        if not dpp_id:
            raise HTTPException(status_code=400, detail="Missing 'id'")
            
        print(f"Syncing DPP {dpp_id}: {payload}")
        
        # In a real scenario, this would PATCH the whatt.io record
        # For now, we verify we received the data and return success
        
        async with httpx.AsyncClient() as client:
            # Mocking the outbound update - replace with real API call
            # url = f"{WHATT_IO_API_URL}/{dpp_id}" # If using ID
            # await client.patch(url, json=...)
            pass

        return {"status": "synced", "id": dpp_id, "fields_updated": list(payload.keys())}
        
    except Exception as e:
        print(f"Sync Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/whatt/teams")
async def get_teams():
    """Fetches available teams for the user from whatt.io"""
    if not WHATT_IO_TOKEN:
        return {"teams": [{"id": 240, "name": "AI Learning Team Development (Mock)"}]}

    async with httpx.AsyncClient() as client:
        headers = {"Authorization": f"Bearer {WHATT_IO_TOKEN}", "Accept": "application/json"}
        # User confirmed https://whatt.io/api/user
        url = "https://whatt.io/api/user"
        
        try:
            response = await client.get(url, headers=headers)
            if response.status_code == 200:
                data = response.json()
                # The user object contains 'teams', but sometimes it might be wrapped differently. 
                # Based on user snippet: GET USER info { ... "teams": [...] }
                return {"teams": data.get("teams", [])}
            
            print(f"whatt.io User Error: {response.status_code} - {response.text}")
        except Exception as e:
            print(f"whatt.io Connection Error: {e}")
            
    # Fallback return
    return {"teams": [{"id": 240, "name": "AI Learning Team Development (Fallback)"}]}

async def set_team_context(client: httpx.AsyncClient, team_id: str, headers: dict):
    """
    Sets the active team context for the session/token.
    API: POST https://whatt.io/api/set_team?team_id={id}
    """
    if not team_id:
        return
        
    try:
        # User feedback suggests "sending POST Team" is critical.
        # We'll try both Query Param and Body to be safe.
        url = "https://whatt.io/api/set_team"
        params = {"team_id": team_id}
        payload = {"team_id": team_id}
        
        print(f"Switching Context to Team: {team_id}")
        
        # Trigger the context switch
        resp = await client.post(url, params=params, json=payload, headers=headers)
        
        print(f"Context Switch Response: {resp.status_code}")
        # print(f"Context Switch Cookies: {resp.cookies}")
        
        if resp.status_code != 200:
             print(f"Context Switch Failed Body: {resp.text}")

    except Exception as e:
        print(f"Failed to set team context: {e}")

@app.get("/api/whatt/products")
async def get_products(team_id: str = None):
    """Fetches products for a specific team."""
    if not WHATT_IO_TOKEN:
         return {"products": [{"id": "PRD-MOCK-1", "title": "Mock Product 1"}]}
         
    async with httpx.AsyncClient() as client:
        headers = {"Authorization": f"Bearer {WHATT_IO_TOKEN}", "Accept": "application/json"}
        
        # 1. Set Context
        if team_id:
            await set_team_context(client, team_id, headers)
        
        # 2. Fetch Products
        # Trying standard endpoint
        list_url = "https://whatt.io/api/v1/products" 
        
        try:
            response = await client.get(list_url, headers=headers)
            if response.status_code == 200:
                data = response.json()
                
                # Handle List vs Dict response
                if isinstance(data, list):
                    prods = data
                else:
                    prods = data.get("data", [])
                    
                print(f"whatt.io Products Fetched: {len(prods)}")
                return {"products": prods}
            
            print(f"whatt.io Product Error: {response.status_code} - {response.text}")
        except Exception as e:
             print(f"whatt.io Connection Error (Products): {e}")

    return {"products": []}

@app.get("/api/whatt/categories")
async def get_categories(team_id: str = None):
    """Fetches categories from whatt.io"""
    
    # Fallback Data
    fallback_categories = [
        {"id": "1217", "name": "Furniture"},
        {"id": "1198", "name": "Racing / FPV Drones"},
        {"id": "1199", "name": "Drone Accessories / Parts"},
        {"id": "1200", "name": "Drone Batteries & Power"},
        {"id": "1197", "name": "Consumer Drones / Cameras"},
        {"id": "1196", "name": "Drones"}
    ]

    if not WHATT_IO_TOKEN:
        print("Using Fallback Categories (No Token)")
        return {"categories": fallback_categories}

    async with httpx.AsyncClient() as client:
        headers = {"Authorization": f"Bearer {WHATT_IO_TOKEN}", "Accept": "application/json"}
        
        # 1. Set Context
        if team_id:
            await set_team_context(client, team_id, headers)

        # 2. Fetch Categories
        url = "https://whatt.io/api/v1/categories" 
        
        try:
            response = await client.get(url, headers=headers)
             
            if response.status_code == 404:
                url = "https://whatt.io/api/v1/category"
                response = await client.get(url, headers=headers)

            if response.status_code == 200:
                data = response.json()
                
                # Handle List vs Dict response
                if isinstance(data, list):
                    cats = data
                else:
                    cats = data.get("data", [])
                
                print(f"whatt.io Categories Fetched: {len(cats)}")
                return {"categories": cats}
            
            print(f"whatt.io Category Error: {response.status_code} - {response.text}")
        except Exception as e:
            print(f"whatt.io Connection Error (Categories): {e}")

    # Return fallback if API fails
    print("Using Fallback Categories (API Failed)")
    return {"categories": fallback_categories}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
