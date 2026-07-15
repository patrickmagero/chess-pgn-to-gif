# main.py - FastAPI Application Router Entrypoint

import os
import uuid
from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from engine.renderer import generate_chess_gif

app = FastAPI(title="Chess Review PGN to GIF Engine")

# Enable Cross-Origin requests for absolute development and production parity
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(CURRENT_DIR, "static")
OUTPUT_DIR = os.path.join(STATIC_DIR, "output")

# Ensure structural asset generation branches exist safely
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Mount the static directory to expose output images to the web client
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.post("/api/generate-gif")
async def api_generate_gif(
    request: Request,
    fps: float = Query(1.0, description="Frames per second frame rate configuration."),
    board: str = Query("wood", description="Visual layout board palette selection."),
    pieces: str = Query("cburnett", description="Graphical representation design choice.")
):
    try:
        # Extract raw text PGN stream payload directly out of body frame
        raw_body_bytes = await request.body()
        pgn_data_string = raw_body_bytes.decode("utf-8")
        
        if not pgn_data_string.strip():
            raise HTTPException(status_code=400, detail="Pasted PGN payload text content cannot be blank.")

        filename = f"review_{uuid.uuid4().hex}.gif"
        target_output_path = os.path.join(OUTPUT_DIR, filename)

        # Forward parameters straight to engine renderer
        generate_chess_gif(
            annotated_pgn_str=pgn_data_string,
            output_path=target_output_path,
            fps=fps,
            board_theme=board,
            piece_theme=pieces
        )

        relative_url = f"/static/output/{filename}"
        return {"success": True, "gif_url": relative_url}

    except ValueError as val_err:
        return JSONResponse(status_code=420, content={"success": False, "detail": str(val_err)})
    except Exception as err:
        return JSONResponse(status_code=500, content={"success": False, "detail": f"Internal compilation failure: {str(err)}"})

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)