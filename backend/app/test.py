import io
import os
import time
import requests
import chess
import chess.pgn
import chess.svg
import imageio
from PIL import Image, ImageDraw

# Attempt to load CairoSVG for high-quality SVG rendering.
# If it's missing, we fall back to drawing a 2D mockup using Pillow.
try:
    import cairosvg
    HAS_CAIROSVG = True
except ImportError:
    HAS_CAIROSVG = False
    print("\n[!] cairosvg not found. Falling back to simple Pillow 2D rendering for mockup test.\n")


# --- 1. Coordinate Mapping ---
def get_square_pixel_coords(square: chess.Square, board_size: int = 400) -> tuple[int, int]:
    """Maps standard chess.Square coordinates to the top-left X/Y pixels of a 400x400 viewbox."""
    file_idx = chess.square_file(square)
    rank_idx = chess.square_rank(square)
    
    # 20px padding default in python-chess SVG, each square is 45px
    square_size = (board_size - 40) // 8 # 45px
    
    x = 20 + (file_idx * square_size)
    y = 20 + ((7 - rank_idx) * square_size)
    return x, y


# --- 2. Fallback Mockup Board Renderer (If no CairoSVG) ---
def render_pillow_mockup(board: chess.Board, board_size: int = 400) -> Image.Image:
    """Draws a clean flat board and piece labels if CairoSVG is unavailable."""
    img = Image.new("RGBA", (board_size, board_size), "#e2d6b5") # Light brown background
    draw = ImageDraw.Draw(img)
    square_size = (board_size - 40) // 8 # 45px
    
    # Draw dark squares
    for rank in range(8):
        for file in range(8):
            if (rank + file) % 2 == 0:
                x = 20 + (file * square_size)
                y = 20 + ((7 - rank) * square_size)
                draw.rectangle([x, y, x + square_size, y + square_size], fill="#b88b4a") # Dark brown
                
    # Overlay text-based piece letters
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece:
            x, y = get_square_pixel_coords(square, board_size)
            # Just drawing the standard letter (e.g., 'K' for White King, 'p' for Black pawn)
            symbol = piece.symbol()
            color = "#FFFFFF" if piece.color == chess.WHITE else "#000000"
            draw.text((x + 15, y + 15), symbol, fill=color)
            
    return img


# --- 3. Base Image Converter ---
def svg_to_pil(svg_string: str) -> Image.Image:
    """Converts a vector board SVG to a Pillow Image."""
    png_bytes = cairosvg.svg2png(bytestring=svg_string.encode("utf-8"))
    return Image.open(io.BytesIO(png_bytes))


# --- 4. Main GIF Generator Loop ---
def generate_chess_gif(annotated_pgn_str: str, output_path: str, fps: float = 1.0):
    game = chess.pgn.read_game(io.StringIO(annotated_pgn_str))
    if not game:
        raise ValueError("Provided PGN is invalid.")
        
    board = game.board()
    frames = []
    # --- Locate our static assets folder safely relative to this file ---
    CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
    ASSETS_DIR = os.path.join(CURRENT_DIR, "static", "assets")
    # Load and resize overlay symbols
    icon_paths = {
        "blunder": os.path.join(ASSETS_DIR, "blunder.png"),
        "mistake": os.path.join(ASSETS_DIR, "mistake.png"),
        "brilliant": os.path.join(ASSETS_DIR, "brilliant.png")
    }
    
    icons = {}
    for key, path in icon_paths.items():
        if os.path.exists(path):
            icons[key] = Image.open(path).convert("RGBA").resize((30, 30))
        else:
            # Create a placeholder colored circle if assets folder is empty
            print(f"[!] {path} not found. Creating a temporary fallback circle.")
            placeholder = Image.new("RGBA", (30, 30), (0, 0, 0, 0))
            draw = ImageDraw.Draw(placeholder)
            color = (255, 0, 0, 255) if key == "blunder" else (255, 165, 0, 255) if key == "mistake" else (0, 191, 255, 255)
            draw.ellipse([2, 2, 28, 28], fill=color)
            icons[key] = placeholder

    print("Step 1: Rendering frame 0 (Starting Board)...")
    if HAS_CAIROSVG:
        svg_data = chess.svg.board(board=board, size=400)
        frames.append(svg_to_pil(svg_data).convert("RGBA"))
    else:
        frames.append(render_pillow_mockup(board).convert("RGBA"))
    
    node = game.root()
    move_count = 1
    while not node.is_end():
        next_node = node.next()
        move = next_node.move
        
        # Render baseline frame with move highlight
        if HAS_CAIROSVG:
            board_svg = chess.svg.board(board=board, lastmove=move, size=400)
            base_img = svg_to_pil(board_svg).convert("RGBA")
        else:
            base_img = render_pillow_mockup(board).convert("RGBA")
            
        # Parse Lichess analysis comments/NAGs
        nags = next_node.nags
        comment = next_node.comment
        
        overlay_key = None
        if 4 in nags or "?? Blunder" in comment:
            overlay_key = "blunder"
        elif 2 in nags or "? Mistake" in comment:
            overlay_key = "mistake"
        elif 7 in nags or "!! Brilliant" in comment:
            overlay_key = "brilliant"
            
        if overlay_key:
            x, y = get_square_pixel_coords(move.to_square)
            icon = icons[overlay_key]
            # Offset overlay slightly to the top-right corner of the square
            base_img.paste(icon, (x + 15, y - 5), icon)
            print(f" -> Move {move_count}: Detected {overlay_key.upper()}! Overlaid icon on {chess.square_name(move.to_square)}")
            
        frames.append(base_img)
        board.push(move)
        node = next_node
        move_count += 1

    print(f"Step 2: Compiling {len(frames)} frames into an animated GIF...")
    duration_ms = int((1.0 / fps) * 1000)
    imageio.mimsave(output_path, frames, duration=duration_ms, loop=0)
    print(f"\n[+] Success! Your animated chess GIF is ready at: {os.path.abspath(output_path)}")


# --- 5. Execution Block ---
if __name__ == "__main__":
    # Create output directory if it doesn't exist
    os.makedirs("assets", exist_ok=True)
    
    # A short sample chess PGN with manual simulation of Lichess-style blunder and mistake tags
    sample_annotated_pgn = """[Event "Local Verification Match"]
[Site "Kilifi, Kenya"]
[Result "1-0"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 h6?! { [%eval 0.45] } 4. d4 exd4 5. Nxd4 d6?? { [%eval 2.10] } ($4) 6. Qh5 Nf6?? { [%eval #] } ($4) 7. Qxf7# 1-0"""

    output_gif = "reviewed_game_test.gif"
    
    print("Starting generation...")
    generate_chess_gif(sample_annotated_pgn, output_gif, fps=0.8)