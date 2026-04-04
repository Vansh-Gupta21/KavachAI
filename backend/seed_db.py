import asyncio
from sqlalchemy import text
from database import engine, AsyncSessionLocal
from models import DarkStore
from uuid import uuid4

async def seed_data():
    async with AsyncSessionLocal() as session:
        # Check if dark stores already exist
        result = await session.execute(text("SELECT count(*) FROM dark_stores"))
        count = result.scalar()
        
        if count > 0:
            print(f"Database already has {count} dark stores. Skipping seed.")
            return

        print("Seeding initial dark store data...")
        
        # Sample dark stores for Bangalore
        stores = [
            DarkStore(
                id=str(uuid4()),
                name="Blinkit Koramangala 4th Block",
                platform="blinkit",
                city="Bangalore",
                state="Karnataka",
                address="123, 4th Block, Koramangala, Bangalore - 560034",
                pincode="560034",
                latitude=12.9340,
                longitude=77.6322,
                delivery_radius_km=3.5,
                node_risk_score=25.0,
                is_active=True
            ),
            DarkStore(
                id=str(uuid4()),
                name="Zepto Koramangala 7th Block",
                platform="zepto",
                city="Bangalore",
                state="Karnataka",
                address="456, 7th Block, Koramangala, Bangalore - 560095",
                pincode="560095",
                latitude=12.9300,
                longitude=77.6250,
                delivery_radius_km=3.0,
                node_risk_score=28.0,
                is_active=True
            ),
            DarkStore(
                id=str(uuid4()),
                name="Swiggy Instamart Indiranagar",
                platform="swiggy",
                city="Bangalore",
                state="Karnataka",
                address="789, 100ft Road, Indiranagar, Bangalore - 560038",
                pincode="560038",
                latitude=12.9716,
                longitude=77.6412,
                delivery_radius_km=4.0,
                node_risk_score=22.0,
                is_active=True
            ),
            DarkStore(
                id=str(uuid4()),
                name="Zepto Whitefield",
                platform="zepto",
                city="Bangalore",
                state="Karnataka",
                address="Outer Ring Rd, Whitefield, Bangalore",
                pincode="560066",
                latitude=12.9698,
                longitude=77.7500,
                delivery_radius_km=5.0,
                node_risk_score=35.0,
                is_active=True
            )
        ]
        
        session.add_all(stores)
        await session.commit()
        print(f"Successfully seeded {len(stores)} dark stores.")

if __name__ == "__main__":
    asyncio.run(seed_data())
