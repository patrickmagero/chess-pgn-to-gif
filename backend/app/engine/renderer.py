import io
import os
import chess
import chess.pgn
import imageio
from PIL import Image, ImageDraw

try:
    import cairosvg
    HAS_CAIROSVG = True
except ImportError:
    HAS_CAIROSVG = False

def render_custom_asset_board(board: chess.Board, board_theme: str, piece_theme: str, board_size: int = 400) -> Image.Image:
    """
    Stitches your local custom PNG board textures and SVG piece assets 
    together into a unified high-resolution frame with proper relative matrix tracking.
    """
    CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
    APP_DIR = os.path.dirname(CURRENT_DIR)
    ASSETS_DIR = os.path.join(APP_DIR, "static", "assets")
    
    # 1. Load and Scale the Base PNG Board Style
    board_path = os.path.join(ASSETS_DIR, "boards", f"{board_theme}.png")
    if os.path.exists(board_path):
        img = Image.open(board_path).convert("RGBA")
        img = img.resize((board_size, board_size), Image.Resampling.LANCZOS)
    else:
        # Fallback to standard color mesh grid if custom file texture is missing
        img = Image.new("RGBA", (board_size, board_size), "#e2d6b5")
        draw = ImageDraw.Draw(img)
        sq_size = board_size // 8
        for r in range(8):
            for f in range(8):
                if (r + f) % 2 != 0:
                    draw.rectangle([f*sq_size, (7-r)*sq_size, (f+1)*sq_size, (7-r+1)*sq_size], fill="#b88b4a")

    # ----------------------------------------------------
    # CONFIGURATION MATRIX ADJUSTMENTS
    # ----------------------------------------------------
    # Tweak BORDER_OFFSET if your custom PNG has an outer frame border with text.
    # For example, if the active square grid is slightly inset, set it to 20 or 24.
    # If the PNG is raw un-bordered squares, keep it at 0.
    BORDER_OFFSET = 0  
    
    playable_area = board_size - (2 * BORDER_OFFSET)
    square_size = playable_area // 8
    
    # Scale pieces to 85% of the square size so they look clean and fit perfectly
    piece_size = int(square_size * 0.85) 
    centering_margin = (square_size - piece_size) // 2

    pieces_dir = os.path.join(ASSETS_DIR, "pieces", piece_theme)

    # 2. Overlay the Vector SVG Pieces with explicit coordinate inversion
    for rank in range(8):       # 0 = 1st Rank, 7 = 8th Rank
        for file in range(8):   # 0 = A-File, 7 = H-File
            
            # Map index using standard python-chess coordinate systems
            square = chess.square(file, rank)
            piece = board.piece_at(square)
            
            if piece:
                # Map coordinates relative to Pillow's top-left (0,0) index rule
                # Rank 0 (A1-H1) drawn at bottom, Rank 7 (A8-H8) drawn at top
                pixel_x = BORDER_OFFSET + (file * square_size) + centering_margin
                pixel_y = BORDER_OFFSET + ((7 - rank) * square_size) + centering_margin
                
                prefix = "w" if piece.color == chess.WHITE else "b"
                piece_name = f"{prefix}{piece.symbol().upper()}.svg"
                piece_path = os.path.join(pieces_dir, piece_name)
                
                if os.path.exists(piece_path):
                    if HAS_CAIROSVG:
                        try:
                            with open(piece_path, "r", encoding="utf-8") as svg_file:
                                svg_data = svg_file.read()
                            
                            png_bytes = cairosvg.svg2png(
                                bytestring=svg_data.encode("utf-8"), 
                                parent_width=piece_size, 
                                parent_height=piece_size
                            )
                            piece_img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
                        except Exception as svg_err:
                            print(f"Cairo parsing error on {piece_name}: {svg_err}")
                            piece_img = Image.new("RGBA", (piece_size, piece_size), (0,0,0,0))
                    else:
                        piece_img = Image.new("RGBA", (piece_size, piece_size), (0,0,0,0))
                    
                    # Stamp the centered piece onto the calculated coordinate grid block
                    img.paste(piece_img, (pixel_x, pixel_y), piece_img)
                else:
                    print(f"Missing asset file layout: {piece_path}")
                
    return img

def generate_chess_gif(annotated_pgn_str: str, output_path: str, fps: float = 1.0, board_theme: str = "wood", piece_theme: str = "cburnett"):
    """
    Parses structural PGN streams, tracks move evaluations, and outputs
    animated review loops using custom background textures and vector icon overlays.
    """
    game = chess.pgn.read_game(io.StringIO(annotated_pgn_str))
    if not game:
        raise ValueError("Provided PGN string is invalid or unparseable.")
        
    board = game.board()
    frames = []
    
    CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
    APP_DIR = os.path.dirname(CURRENT_DIR)
    OVERLAY_DIR = os.path.join(APP_DIR, "static", "assets")
    
    icon_paths = {
        "blunder": os.path.join(OVERLAY_DIR, "blunder.png"),
        "mistake": os.path.join(OVERLAY_DIR, "mistake.png"),
        "inaccuracy": os.path.join(OVERLAY_DIR, "inaccuracy.png"),
        "best_move": os.path.join(OVERLAY_DIR, "best_move.png")
    }
    
    # Load review overlay move classification badges
    icons = {}
    for key, path in icon_paths.items():
        if os.path.exists(path):
            icons[key] = Image.open(path).convert("RGBA").resize((20, 20))
        else:
            placeholder = Image.new("RGBA", (30, 30), (0, 0, 0, 0))
            draw = ImageDraw.Draw(placeholder)
            color = (239,83,84,255) if key=="blunder" else (255,167,38,255) if key=="mistake" else (255,235,59,255) if key=="inaccuracy" else (102,187,106,255)
            draw.ellipse([2, 2, 28, 28], fill=color)
            icons[key] = placeholder

    # Draw initial setup start frame position
    frames.append(render_custom_asset_board(board, board_theme, piece_theme).convert("RGBA"))
    
    for node in game.mainline():
        move = node.move
        board.push(move)
        
        base_img = render_custom_asset_board(board, board_theme, piece_theme).convert("RGBA")
            
        nags = node.nags
        comment = node.comment or ""
        overlay_key = None
        
        if 4 in nags or "Blunder" in comment or "??" in comment:
            overlay_key = "blunder"
        elif 2 in nags or "Mistake" in comment or "?" in comment:
            if "??" not in comment:
                overlay_key = "mistake"
        elif 6 in nags or "Inaccuracy" in comment or "?!" in comment:
            overlay_key = "inaccuracy"
        elif 1 in nags or "Best Move" in comment or "!" in comment:
            overlay_key = "best_move"
            
        if overlay_key:
            file_idx = chess.square_file(move.to_square)
            rank_idx = chess.square_rank(move.to_square)
            
            # Recalculate square dimensions relative to 400px baseline canvas size
            x = file_idx * (400 // 8)
            y = (7 - rank_idx) * (400 // 8)
            
            icon = icons[overlay_key]
            # Overlay badge cleanly near top corner of moved target piece square
            base_img.paste(icon, (x + 15, y - 5), icon)
            
        frames.append(base_img)

    duration_ms = int((1.0 / fps) * 1000)
    imageio.mimsave(output_path, frames, duration=duration_ms, loop=0)