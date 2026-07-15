// app.js - Full Lichess Metric Model with Dynamic Dashboard Progress & Live Board Preview

let engineWorker = null;
let gameMoves = [];
let currentMoveIndex = 0;
let annotatedMoves = [];
let currentMoveIndexEvaluation = { eval: 0.00, isMate: false };
let analysisBoard = null; 

// DOM Elements cache
let renderBtn, pgnInput, statusCard, progressBar, statusTitle, statusPercent;
let moveBox, evalBox, valueBox, resultCard, uploadBtn, pgnFileInput, fileStatusMsg;
let boardThemeSelect, pieceThemeSelect, boardPreviewContainer;

// Color theme hex definitions mirroring backend assets exactly
const themeColors = {
    "wood": {"light": "#e2d6b5", "dark": "#b88b4a"},
    "green": {"light": "#ffffdd", "dark": "#86a666"},
    "dark": {"light": "#e5e5e5", "dark": "#777777"},
    "blue": {"light": "#dee3e6", "dark": "#70a2a6"}
};

function initDomReferences() {
    renderBtn = document.getElementById('render-btn');
    pgnInput = document.getElementById('pgn-input');
    statusCard = document.getElementById('status-card');
    progressBar = document.getElementById('progress-bar');
    statusTitle = document.getElementById('status-title');
    statusPercent = document.getElementById('status-percent');
    moveBox = document.getElementById('move-box');
    evalBox = document.getElementById('eval-box');
    valueBox = document.getElementById('value-box');
    resultCard = document.getElementById('result-card');
    uploadBtn = document.getElementById('upload-btn');
    pgnFileInput = document.getElementById('pgn-file-input');
    fileStatusMsg = document.getElementById('file-status-msg');
    boardThemeSelect = document.getElementById('board-theme');
    pieceThemeSelect = document.getElementById('piece-theme');
    boardPreviewContainer = document.getElementById('board-preview');
}

function initEngine() {
    console.log("Initializing Stockfish Engine Worker...");
    engineWorker = new Worker('src/stockfish.js');
    engineWorker.onmessage = function(event) {
        handleEngineMessage(event.data);
    };
    engineWorker.postMessage('uci');
}

// Builds the visual mini 8x8 preview grid container elements programmatically
function renderLivePreviewBoard() {
    if (!boardPreviewContainer) return;
    boardPreviewContainer.innerHTML = "";

    const activeBoard = boardThemeSelect.value;  // 'wood', 'green', 'dark', 'blue'
    const activePieceSet = pieceThemeSelect.value;

    // Direct background image attachment mapping to your custom static PNG textures
    const boardUrl = `http://127.0.0.1:8000/static/assets/boards/${activeBoard}.png`;
    boardPreviewContainer.style.backgroundImage = `url('${boardUrl}')`;
    boardPreviewContainer.style.backgroundSize = "cover";

    const initialLayout = [
        ['r','n','b','q','k','b','n','r'],
        ['p','p','p','p','p','p','p','p'],
        ['','','','','','','',''],
        ['','','','','','','',''],
        ['','','','','','','',''],
        ['','','','','','','',''],
        ['P','P','P','P','P','P','P','P'],
        ['R','N','B','Q','K','B','N','R']
    ];

    for (let r = 0; r < 8; r++) {
        for (let f = 0; f < 8; f++) {
            const squareSquare = document.createElement('div');
            squareSquare.className = "preview-square"; 
            // Transparent layout fields overlaying your solid PNG texture board image below
            squareSquare.style.backgroundColor = "transparent"; 
            
            const piece = initialLayout[r][f];
            if (piece) {
                const isWhite = piece === piece.toUpperCase();
                const pieceLetter = piece.toUpperCase();
                const prefix = isWhite ? 'w' : 'b';
                
                // Point directly to the SVG pieces inside your live local assets folder
                const assetFileName = `${prefix}${pieceLetter}.svg`;
                const pieceUrl = `http://127.0.0.1:8000/static/assets/pieces/${activePieceSet}/${assetFileName}`;
                
                squareSquare.style.backgroundImage = `url('${pieceUrl}')`;
                squareSquare.style.backgroundSize = "85%";
                squareSquare.style.backgroundRepeat = "no-repeat";
                squareSquare.style.backgroundPosition = "center";
            }
            
            boardPreviewContainer.appendChild(squareSquare);
        }
    }
}

async function analyzeGame(rawPgn) {
    if (!rawPgn || !rawPgn.trim()) {
        alert("Please paste a PGN or upload a file first.");
        return;
    }

    let parser = new Chess();
    try {
        const success = parser.load_pgn(rawPgn.trim());
        if (!success) {
            parser = new Chess(rawPgn.trim());
        }
    } catch (e) {
        alert("Invalid PGN text provided or failed to parse.");
        console.error("Chess.js parse error:", e);
        return;
    }

    gameMoves = parser.history({ verbose: true });
    
    if (gameMoves.length === 0) {
        alert("No moves found in the provided PGN.");
        return;
    }

    renderBtn.disabled = true;
    resultCard.style.display = "none";
    statusCard.style.display = "flex";
    statusTitle.innerText = "Analyzing your game with Stockfish...";
    
    currentMoveIndex = 0;
    annotatedMoves = [];
    analysisBoard = new Chess(); 

    console.log(`Starting local engine review for ${gameMoves.length} moves...`);
    analyzeNextMove();
}

function analyzeNextMove() {
    if (currentMoveIndex >= gameMoves.length) {
        statusTitle.innerText = "Generating GIF...";
        console.log("Engine review complete! Finalizing PGN annotations...");
        compileAndSendPgn();
        return;
    }

    currentMoveIndexEvaluation = { eval: 0.00, isMate: false };
    const currentMove = gameMoves[currentMoveIndex];
    
    const moveNumber = Math.floor(currentMoveIndex / 2) + 1;
    const prefix = currentMove.color === 'w' ? `${moveNumber}. ` : `${moveNumber}... `;
    moveBox.innerText = `${prefix}${currentMove.san}`;

    const percentComplete = Math.floor((currentMoveIndex / gameMoves.length) * 100);
    progressBar.style.width = `${percentComplete}%`;
    statusPercent.innerText = `${percentComplete}%`;

    const validMove = analysisBoard.move(currentMove.san);
    if (!validMove) {
        console.error(`Move sequence broken at index ${currentMoveIndex}: ${currentMove.san}`);
        compileAndSendPgn();
        return;
    }

    if (analysisBoard.in_checkmate() || analysisBoard.in_draw()) {
        processTerminalMove();
        return;
    }

    const fenPosition = analysisBoard.fen();
    engineWorker.postMessage(`position fen ${fenPosition}`);
    engineWorker.postMessage('go depth 18 movetime 600'); 
}

function handleEngineMessage(line) {
    if (line.startsWith('info') && line.includes('score')) {
        const scoreMatch = line.match(/score cp (-?\d+)/);
        const mateMatch = line.match(/score mate (-?\d+)/);
        
        let evaluation = 0.00; 
        let isMate = false;

        if (scoreMatch) {
            evaluation = parseInt(scoreMatch[1]) / 100;
        } else if (mateMatch) {
            evaluation = parseInt(mateMatch[1]);
            isMate = true;
        }

        currentMoveIndexEvaluation = { eval: evaluation, isMate: isMate };
        updateLiveEvalUI();
    }

    if (line.startsWith('bestmove')) {
        commitMoveAnalysis(false);
    }
}

function updateLiveEvalUI() {
    const moveData = gameMoves[currentMoveIndex];
    let displayScore = currentMoveIndexEvaluation.eval;
    
    if (moveData && moveData.color === 'w') {
        displayScore = -displayScore;
    }
    
    if (currentMoveIndexEvaluation.isMate) {
        valueBox.innerText = `M${Math.abs(currentMoveIndexEvaluation.eval)}`;
        evalBox.style.borderColor = currentMoveIndexEvaluation.eval > 0 ? "#22c55e" : "#ef4444";
    } else {
        valueBox.innerText = displayScore > 0 ? `+${displayScore.toFixed(2)}` : displayScore.toFixed(2);
        if (Math.abs(displayScore) < 0.8) {
            evalBox.style.borderColor = "var(--border-color)";
        } else {
            evalBox.style.borderColor = displayScore > 0 ? "#22c55e" : "#ef4444";
        }
    }
}

function getLichessWinPercent(whiteEval, isMate) {
    if (isMate) {
        return whiteEval > 0 ? 1.0 : 0.0;
    }
    return 0.5 + 0.5 * (2 / (1 + Math.exp(-0.4 * whiteEval)) - 1);
}

function commitMoveAnalysis(isTerminal, terminalType = "") {
    const moveData = gameMoves[currentMoveIndex];
    const playerColor = moveData.color;
    
    let currentWhiteEval = 0.00;

    if (isTerminal) {
        currentWhiteEval = (terminalType === "checkmate") ? (playerColor === 'w' ? 100.0 : -100.0) : 0.00;
    } else {
        currentWhiteEval = currentMoveIndexEvaluation.eval;
        if (playerColor === 'w') {
            currentWhiteEval = -currentWhiteEval; 
        }
        if (currentMoveIndexEvaluation.isMate) {
            currentWhiteEval = currentWhiteEval > 0 ? 100.0 : -100.0;
        }
    }

    let currentWinPercent = getLichessWinPercent(currentWhiteEval, currentMoveIndexEvaluation.isMate || (isTerminal && terminalType === "checkmate"));
    
    let winPercentDrop = 0;
    if (currentMoveIndex > 0) {
        let prevWinPercent = annotatedMoves[currentMoveIndex - 1].winPercent;
        if (playerColor === 'w') {
            winPercentDrop = prevWinPercent - currentWinPercent;
        } else {
            winPercentDrop = currentWinPercent - prevWinPercent;
        }
    } else {
        winPercentDrop = playerColor === 'w' ? (0.52 - currentWinPercent) : (currentWinPercent - 0.52);
    }

    let classification = "";
    let nag = "";

    if (terminalType === "checkmate") {
        classification = "Best Move";
        nag = " $1";
    } else if (terminalType === "draw") {
        classification = "Normal";
    } else {
        if (winPercentDrop >= 0.30) {
            classification = "Blunder";
            nag = " $4";
        } else if (winPercentDrop >= 0.20) {
            classification = "Mistake";
            nag = " $2";
        } else if (winPercentDrop >= 0.10) {
            classification = "Inaccuracy";
            nag = " $6";
        } else if (winPercentDrop <= 0.02 && winPercentDrop >= -0.02) {
            classification = "Best Move";
            nag = " $1";
        }
    }

    annotatedMoves.push({
        san: moveData.san,
        displayEval: isTerminal && terminalType === "checkmate" ? "Mate" : currentWhiteEval.toFixed(2),
        absoluteWhiteEval: currentWhiteEval, 
        winPercent: currentWinPercent,
        comment: classification ? ` { ${classification} }` : "",
        nag: nag
    });

    console.log(`Move ${currentMoveIndex + 1}/${gameMoves.length}: ${moveData.san} | Drop: ${(winPercentDrop * 100).toFixed(1)}% [${classification || "Normal"}]`);
    
    currentMoveIndex++;
    setTimeout(analyzeNextMove, 10);
}

function processTerminalMove() {
    if (analysisBoard.in_checkmate()) {
        commitMoveAnalysis(true, "checkmate");
    } else {
        commitMoveAnalysis(true, "draw");
    }
}

async function compileAndSendPgn() {
    let outputPgnString = "";
    annotatedMoves.forEach((item, index) => {
        if (index % 2 === 0) {
            outputPgnString += `${Math.floor(index / 2) + 1}. `;
        }
        outputPgnString += `${item.san}${item.nag}${item.comment} {[%eval ${item.displayEval}]} `;
    });

    const finalPayload = outputPgnString.trim();
    const selectedBoard = boardThemeSelect.value;
    const selectedPieces = pieceThemeSelect.value;

    const targetApiUrl = `http://127.0.0.1:8000/api/generate-gif?fps=1.2&board=${selectedBoard}&pieces=${selectedPieces}`;
    console.log("Sending payload to route:", targetApiUrl);

    try {
        const response = await fetch(targetApiUrl, {
            method: 'POST',
            headers: { 'Content-Type': 'text/plain' },
            body: finalPayload
        });

        const data = await response.json();
        statusCard.style.display = "none";
        renderBtn.disabled = false;

        if (response.ok && data.success) {
            console.log("GIF Successfully Rendered!");
            displayGifResult(`http://127.0.0.1:8000${data.gif_url}`);
        } else {
            alert("An execution error occurred generating your review animation.");
            console.error("Rendering pipeline execution failed:", data.detail || data);
        }
    } catch (err) {
        statusCard.style.display = "none";
        renderBtn.disabled = false;
        console.error("Network communication failure connecting to local server:", err);
    }
}

function displayGifResult(url) {
    resultCard.style.display = "block";
    const container = document.getElementById('result-container');
    
    container.innerHTML = `
        <h3>Your Animated Chess Review is Ready!</h3>
        <div class="gif-wrapper">
            <img src="${url}" alt="Rendered Chess Review Game" />
        </div>
        <br>
        <button id="direct-download-btn" class="download-btn">Download Animated GIF</button>
    `;

    document.getElementById('direct-download-btn').addEventListener('click', async function() {
        const btn = this;
        const originalText = btn.innerText;
        btn.innerText = "Downloading...";
        btn.disabled = true;

        try {
            const response = await fetch(url);
            const blob = await response.blob();
            const blobUrl = window.URL.createObjectURL(blob);
            const downloadLink = document.createElement('a');
            
            downloadLink.href = blobUrl;
            downloadLink.download = `chess_review_${Date.now()}.gif`;
            
            document.body.appendChild(downloadLink);
            downloadLink.click();
            
            document.body.removeChild(downloadLink);
            window.URL.revokeObjectURL(blobUrl);
        } catch (err) {
            console.error("Local asset download execution failed:", err);
            alert("Download failed.");
        } finally {
            btn.innerText = originalText;
            btn.disabled = false;
        }
    });
}

window.onload = function() {
    initDomReferences();
    initEngine();
    
    renderLivePreviewBoard();

    if (boardThemeSelect) {
        boardThemeSelect.addEventListener('change', renderLivePreviewBoard);
    }
    if (pieceThemeSelect) {
        pieceThemeSelect.addEventListener('change', renderLivePreviewBoard);
    }
    
    if (renderBtn) {
        renderBtn.addEventListener('click', function() {
            analyzeGame(pgnInput.value);
        });
    }

    if (uploadBtn && pgnFileInput) {
        uploadBtn.addEventListener('click', () => pgnFileInput.click());
        pgnFileInput.addEventListener('change', function(e) {
            const file = e.target.files[0];
            if (!file) return;

            fileStatusMsg.innerText = `Loaded: ${file.name}`;
            const reader = new FileReader();
            reader.onload = function(evt) {
                pgnInput.value = evt.target.result;
            };
            reader.readAsText(file);
        });
    }
};