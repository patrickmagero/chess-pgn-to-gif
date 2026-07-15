import os
from engine.renderer import generate_chess_gif

if __name__ == "__main__":
    # Corrected: The blunder annotation ($4 and ?? Blunder) is now attached directly to Nf6!
    browser_analyzed_pgn = """[Event "Local Mock Game"]
[Site "Browser Engine"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 h6 4. d4 exd4 5. Nxd4 d6 6. Qh5 Nf6 {[%eval 9.99] $4 ?? Blunder} 7. Qxf7# {[%eval 99.99]} *"""
    
    output_dir = "static"
    output_gif = os.path.join(output_dir, "hybrid_pipeline_output.gif")
    
    # Ensure static directory exists
    os.makedirs(output_dir, exist_ok=True)
    
    print("=" * 60)
    print("STARTING HYBRID BACKEND OFFLINE RENDER TEST")
    print("=" * 60)
    
    try:
        print("[Step 1] Handing browser-annotated PGN to local renderer...")
        # We render at 1.0 FPS
        generate_chess_gif(browser_analyzed_pgn, output_gif, fps=1.0)
        
        print("\n" + "=" * 60)
        print("SUCCESS! OFFLINE RENDER TEST PASSED.")
        print(f"Output GIF generated at: {os.path.abspath(output_gif)}")
        print("=" * 60)
        
    except Exception as e:
        print("\n" + "!" * 60)
        print(f"TEST FAILED: {e}")
        print("!" * 60)