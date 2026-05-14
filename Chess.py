import pygame
import chess
import sys
from datetime import datetime

# ==============================================================================
# 1. SYSTEM INITIALISATION & CONFIGURATION CONSTANTS
# ==============================================================================
pygame.init()
SQUARE_SIZE, UI_HEIGHT, SIDEBAR_WIDTH = 60, 60, 300
BOARD_W = BOARD_H = SQUARE_SIZE * 8
WIDTH, HEIGHT = BOARD_W + SIDEBAR_WIDTH, BOARD_H + UI_HEIGHT
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Python Chess Suite")

# Universal Colour Palette
LIGHT_SQ, DARK_SQ = (232, 235, 239), (125, 135, 150)
RED_CHECK = (255, 60, 60)
UI_BG, SIDEBAR_BG, PANEL_BG = (50, 50, 50), (40, 40, 40), (30, 30, 30)
TEXT_CLR, MUTED_CLR, ACTIVE_CLR = (255, 255, 255), (180, 180, 180), (46, 204, 113)
BTN_BG, BTN_HOVER, OVERLAY_BG = (75, 85, 95), (95, 105, 115), (20, 20, 20, 220)
HIGHLIGHT = (241, 196, 15)

# Semi-Transparent Blue Marker Elements (Using Pygame Surfaces with SRCALPHA)
BLUE_DOT_CLR = (41, 128, 185, 160)
BLUE_SEL_SURF = pygame.Surface((SQUARE_SIZE, SQUARE_SIZE), pygame.SRCALPHA)
BLUE_SEL_SURF.fill((41, 128, 185, 100))

# Structural Application States
STATE_MENU, STATE_PLAYING, STATE_HISTORY_TAB, STATE_REPLAY = 0, 1, 2, 3
current_state = STATE_MENU

# Time Control Settings
cfg_mins, cfg_inc = 5, 3
white_time = black_time = float(cfg_mins * 60)
time_expired = False
manual_end_reason = ""
game_started_clock_active = False  

# Persistent Records Database
game_archives = [] 
selected_archive_idx = -1
replay_move_idx = 0

# Match Selection & Selection State Engines
board = chess.Board() 
selected_sq = None
legal_dests = []
move_history_san = []

# Promotion Sub-State Machine Tracking
promo_pending = False
promo_from = promo_to = None
promo_rects = {}  # Maps chess.PieceType to pygame.Rect handles

# Layout Bounding Boxes (Pre-calculated Dimensions)
start_btn = pygame.Rect((WIDTH - 260) // 2, 400, 260, 45)
tab_btn = pygame.Rect((WIDTH - 260) // 2, 460, 260, 45)
back_btn = pygame.Rect((WIDTH - 220) // 2, 510, 220, 42)

base_plus = pygame.Rect((WIDTH // 2) + 70, 230, 45, 35)
base_minus = pygame.Rect((WIDTH // 2) - 115, 230, 45, 35)
inc_plus = pygame.Rect((WIDTH // 2) + 70, 310, 45, 35)
inc_minus = pygame.Rect((WIDTH // 2) - 115, 310, 45, 35)

presets = [(1, 0, "1 + 0"), (3, 2, "3 + 2"), (5, 0, "5 + 0"), (10, 5, "10 + 5")]
preset_rects = [pygame.Rect((WIDTH - 420) // 2 + (i * 108), 140, 96, 38) for i in range(4)]

resign_btn = pygame.Rect(210, BOARD_H + 15, 110, UI_HEIGHT - 30)
draw_btn = pygame.Rect(330, BOARD_H + 15, 110, UI_HEIGHT - 30)
hud_action_btn = pygame.Rect(BOARD_W + 25, BOARD_H + 15, SIDEBAR_WIDTH - 50, UI_HEIGHT - 30)

history_item_rects = []
rep_prev_btn = pygame.Rect(BOARD_W + 20, 410, 120, 42)
rep_next_btn = pygame.Rect(BOARD_W + 160, 410, 120, 42)

IMAGES, SMALL_IMAGES = {}, {}

# ==============================================================================
# 2. CORE UTILITY DATA PIPELINES
# ==============================================================================
def load_piece_images():
    """Slices, scales, and assigns sprite texture sheets to state mappings."""
    try:
        sprite_sheet = pygame.image.load("pieces.png").convert_alpha()
        sheet_w, sheet_h = sprite_sheet.get_size()
        w, h = sheet_w // 6, sheet_h // 2
        pieces = ['K', 'Q', 'R', 'B', 'N', 'P']
        for i, p in enumerate(pieces):
            IMAGES[p] = pygame.transform.scale(sprite_sheet.subsurface((i*w, h, w, h)), (SQUARE_SIZE, SQUARE_SIZE))
            IMAGES[p.lower()] = pygame.transform.scale(sprite_sheet.subsurface((i*w, 0, w, h)), (SQUARE_SIZE, SQUARE_SIZE))
            SMALL_IMAGES[p] = pygame.transform.scale(IMAGES[p], (22, 22))
            SMALL_IMAGES[p.lower()] = pygame.transform.scale(IMAGES[p.lower()], (22, 22))
    except Exception:
        # Fallback standard geometric representations if texture asset files are missing
        for p in ['K','Q','R','B','N','P','k','q','r','b','n','p']:
            surf = pygame.Surface((SQUARE_SIZE, SQUARE_SIZE), pygame.SRCALPHA)
            pygame.draw.circle(surf, (240,240,240) if p.isupper() else (20,20,20), (SQUARE_SIZE//2, SQUARE_SIZE//2), SQUARE_SIZE//3)
            IMAGES[p] = surf
            sm_surf = pygame.Surface((22, 22), pygame.SRCALPHA)
            pygame.draw.circle(sm_surf, (240,240,240) if p.isupper() else (20,20,20), (11, 11), 8)
            SMALL_IMAGES[p] = sm_surf

def get_captured_counts():
    """Computes lost materials by checking current board positions against full sets."""
    counts = {'P': 8, 'N': 2, 'B': 2, 'R': 2, 'Q': 1, 'p': 8, 'n': 2, 'b': 2, 'r': 2, 'q': 1}
    for sq in chess.SQUARES:
        p = board.piece_at(sq)
        if p and p.piece_type != chess.KING: 
            counts[p.symbol()] -= 1
    w_lost = [p for p in ['Q', 'R', 'B', 'N', 'P'] for _ in range(counts[p])]
    b_lost = [p for p in ['q', 'r', 'b', 'n', 'p'] for _ in range(counts[p])]
    return w_lost, b_lost

def format_history_pairs(move_list):
    """Packages standard linear SAN tracks into structured dual turn columns."""
    return [f"{(i//2)+1}. {move_list[i]} {move_list[i+1] if i+1 < len(move_list) else ''}".strip() for i in range(0, len(move_list), 2)]

def archive_completed_match(outcome_str):
    """Serializes finished state vectors cleanly into global storage arrays."""
    game_archives.append({
        'date': datetime.now().strftime("%d/%m %H:%M"),
        'outcome': outcome_str,
        'moves': list(board.move_stack),
        'san': list(move_history_san)
    })

# ==============================================================================
# 3. RENDER SUBROUTINES & GRAPHICS ENGINES
# ==============================================================================
def render_menu(f, sf):
    screen.fill(SIDEBAR_BG)
    mx, my = pygame.mouse.get_pos()
    
    lbl = f.render("CHESS GAME MANAGER", True, TEXT_CLR)
    screen.blit(lbl, ((WIDTH - lbl.get_width()) // 2, 40))
    
    for i, r in enumerate(preset_rects):
        m, inc, txt = presets[i]
        active = (cfg_mins == m and cfg_inc == inc)
        pygame.draw.rect(screen, ACTIVE_CLR if active else (BTN_HOVER if r.collidepoint(mx, my) else BTN_BG), r, border_radius=4)
        t_surf = sf.render(txt, True, UI_BG if active else TEXT_CLR)
        screen.blit(t_surf, t_surf.get_rect(center=r.center))

    screen.blit(sf.render("Base Duration (Minutes)", True, MUTED_CLR), ((WIDTH - sf.render("Base Duration (Minutes)", True, MUTED_CLR).get_width()) // 2, 200))
    screen.blit(f.render(f"{cfg_mins} m", True, TEXT_CLR), ((WIDTH - f.render(f"{cfg_mins} m", True, TEXT_CLR).get_width()) // 2, 235))
    screen.blit(sf.render("Increment Delay (Seconds)", True, MUTED_CLR), ((WIDTH - sf.render("Increment Delay (Seconds)", True, MUTED_CLR).get_width()) // 2, 285))
    screen.blit(f.render(f"{cfg_inc} s", True, TEXT_CLR), ((WIDTH - f.render(f"{cfg_inc} s", True, TEXT_CLR).get_width()) // 2, 315))
    
    for r, txt in [(base_plus, "+"), (base_minus, "-"), (inc_plus, "+"), (inc_minus, "-")]:
        pygame.draw.rect(screen, BTN_HOVER if r.collidepoint(mx, my) else BTN_BG, r, border_radius=4)
        t = f.render(txt, True, TEXT_CLR)
        screen.blit(t, t.get_rect(center=r.center))
        
    for r, text in [(start_btn, "START MATCH"), (tab_btn, f"MATCH HISTORY LAB ({len(game_archives)})")]:
        pygame.draw.rect(screen, BTN_HOVER if r.collidepoint(mx, my) else BTN_BG, r, border_radius=6)
        t = f.render(text, True, TEXT_CLR)
        screen.blit(t, t.get_rect(center=r.center))

def render_gameplay(f, sf, game_over):
    screen.fill(SIDEBAR_BG)
    mx, my = pygame.mouse.get_pos()
    
    for r in range(8):
        for c in range(8):
            sq = chess.square(c, 7 - r)
            clr = LIGHT_SQ if (r + c) % 2 == 0 else DARK_SQ
            if board.is_check() and board.piece_at(sq) and board.piece_at(sq).piece_type == chess.KING and board.piece_at(sq).color == board.turn:
                clr = RED_CHECK
            pygame.draw.rect(screen, clr, pygame.Rect(c * SQUARE_SIZE, r * SQUARE_SIZE, SQUARE_SIZE, SQUARE_SIZE))

    if selected_sq is not None:
        sel_c = chess.square_file(selected_sq)
        sel_r = 7 - chess.square_rank(selected_sq)
        screen.blit(BLUE_SEL_SURF, (sel_c * SQUARE_SIZE, sel_r * SQUARE_SIZE))

    for r in range(8):
        for c in range(8):
            sq = chess.square(c, 7 - r)
            piece = board.piece_at(sq)
            if piece:
                screen.blit(IMAGES[piece.symbol()], (c * SQUARE_SIZE, r * SQUARE_SIZE))
                
            if sq in legal_dests:
                dot_surf = pygame.Surface((SQUARE_SIZE, SQUARE_SIZE), pygame.SRCALPHA)
                if piece:
                    pygame.draw.circle(dot_surf, (231, 76, 60, 200), (SQUARE_SIZE // 2, SQUARE_SIZE // 2), 20, width=3)
                else:
                    pygame.draw.circle(dot_surf, BLUE_DOT_CLR, (SQUARE_SIZE // 2, SQUARE_SIZE // 2), 7)
                screen.blit(dot_surf, (c * SQUARE_SIZE, r * SQUARE_SIZE))

    w_lost, b_lost = get_captured_counts()
    screen.blit(sf.render("White Casualties:", True, TEXT_CLR), (BOARD_W + 15, 10))
    for i, p in enumerate(w_lost): screen.blit(SMALL_IMAGES[p], (BOARD_W + 15 + (i % 11) * 24, 30 + (i // 11) * 22))
    screen.blit(sf.render("Black Casualties:", True, TEXT_CLR), (BOARD_W + 15, 100))
    for i, p in enumerate(b_lost): screen.blit(SMALL_IMAGES[p], (BOARD_W + 15 + (i % 11) * 24, 120 + (i // 11) * 22))

    box = pygame.Rect(BOARD_W + 12, 190, SIDEBAR_WIDTH - 24, BOARD_H - 205)
    pygame.draw.rect(screen, PANEL_BG, box, border_radius=4)
    screen.blit(sf.render("Match Event Logs:", True, TEXT_CLR), (BOARD_W + 15, 172))
    lines = format_history_pairs(move_history_san)[-15:]
    for idx, line in enumerate(lines): screen.blit(sf.render(line, True, MUTED_CLR), (box.x + 10, box.y + 10 + idx * 18))

    pygame.draw.rect(screen, UI_BG, (0, BOARD_H, WIDTH, UI_HEIGHT))
    
    wc = ACTIVE_CLR if board.turn == chess.WHITE and not game_over and game_started_clock_active else TEXT_CLR
    bc = ACTIVE_CLR if board.turn == chess.BLACK and not game_over and game_started_clock_active else TEXT_CLR
    
    if not game_started_clock_active and not game_over:
        wc = bc = MUTED_CLR

    screen.blit(f.render(f"W: {int(white_time)//60:02d}:{int(white_time)%60:02d}", True, RED_CHECK if white_time <=0 else wc), (20, BOARD_H + 20))
    screen.blit(f.render(f"B: {int(black_time)//60:02d}:{int(black_time)%60:02d}", True, RED_CHECK if black_time <=0 else bc), (115, BOARD_H + 20))

    if not game_over:
        for r, txt in [(resign_btn, "RESIGN"), (draw_btn, "OFFER DRW")]:
            pygame.draw.rect(screen, BTN_HOVER if r.collidepoint(mx, my) else BTN_BG, r, border_radius=4)
            t = sf.render(txt, True, TEXT_CLR)
            screen.blit(t, t.get_rect(center=r.center))
            
    # FIXED: The button text defaults to "MAIN MENU", and renders exclusively if game_over is triggered
    if game_over:
        pygame.draw.rect(screen, BTN_HOVER if hud_action_btn.collidepoint(mx, my) else BTN_BG, hud_action_btn, border_radius=4)
        b_txt = f.render("MAIN MENU", True, TEXT_CLR)
        screen.blit(b_txt, b_txt.get_rect(center=hud_action_btn.center))

    if promo_pending:
        ox, oy = (BOARD_W - 280) // 2, (BOARD_H - 100) // 2
        overlay = pygame.Surface((BOARD_W, BOARD_H), pygame.SRCALPHA)
        overlay.fill(OVERLAY_BG)
        screen.blit(overlay, (0, 0))
        pygame.draw.rect(screen, UI_BG, (ox, oy, 280, 100), border_radius=6)
        pieces = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]
        syms = ['Q', 'R', 'B', 'N'] if board.turn == chess.WHITE else ['q', 'r', 'b', 'n']
        promo_rects.clear()
        for idx, p_type in enumerate(pieces):
            r = pygame.Rect(ox + 15 + idx * 65, oy + 25, 55, 50)
            promo_rects[p_type] = r
            pygame.draw.rect(screen, BTN_HOVER if r.collidepoint(mx, my) else BTN_BG, r, border_radius=4)
            screen.blit(IMAGES[syms[idx]], (r.x + 2, r.y))

def render_history_tab(f, sf):
    global history_item_rects
    screen.fill(SIDEBAR_BG)
    mx, my = pygame.mouse.get_pos()
    
    title = f.render("MATCH LOG COMPILATION", True, TEXT_CLR)
    screen.blit(title, ((WIDTH - title.get_width()) // 2, 25))
    
    frame = pygame.Rect(35, 70, WIDTH - 70, 420)
    pygame.draw.rect(screen, PANEL_BG, frame, border_radius=6)
    
    history_item_rects = []
    
    if not game_archives:
        m = f.render("No archived records saved.", True, MUTED_CLR)
        screen.blit(m, m.get_rect(center=frame.center))
    else:
        for idx, entry in enumerate(game_archives[-8:]):
            yy = frame.y + 15 + idx * 48
            item_rect = pygame.Rect(frame.x + 15, yy, frame.width - 30, 42)
            history_item_rects.append((item_rect, len(game_archives) - len(game_archives[-8:]) + idx))
            
            bg_clr = BTN_HOVER if item_rect.collidepoint(mx, my) else UI_BG
            pygame.draw.rect(screen, bg_clr, item_rect, border_radius=4)
            
            screen.blit(sf.render(entry['date'], True, MUTED_CLR), (frame.x + 30, yy + 13))
            screen.blit(sf.render(f"Result: {entry['outcome']}", True, HIGHLIGHT), (frame.x + 160, yy + 13))
            screen.blit(sf.render("CLICK TO REPLAY", True, ACTIVE_CLR) if item_rect.collidepoint(mx, my) else sf.render(f"Moves: {len(entry['moves'])}", True, TEXT_CLR), (frame.width - 130, yy + 13))
            
    pygame.draw.rect(screen, BTN_HOVER if back_btn.collidepoint(mx, my) else BTN_BG, back_btn, border_radius=6)
    bt = f.render("RETURN TO MENU", True, TEXT_CLR)
    screen.blit(bt, bt.get_rect(center=back_btn.center))

def render_replay_mode(f, sf):
    screen.fill(SIDEBAR_BG)
    mx, my = pygame.mouse.get_pos()
    archive = game_archives[selected_archive_idx]
    
    v_board = chess.Board() 
    for m in archive['moves'][:replay_move_idx]: 
        v_board.push(m)
        
    for r in range(8):
        for c in range(8):
            sq = chess.square(c, 7 - r)
            clr = LIGHT_SQ if (r + c) % 2 == 0 else DARK_SQ
            pygame.draw.rect(screen, clr, pygame.Rect(c * SQUARE_SIZE, r * SQUARE_SIZE, SQUARE_SIZE, SQUARE_SIZE))
            if v_board.piece_at(sq): 
                screen.blit(IMAGES[v_board.piece_at(sq).symbol()], (c * SQUARE_SIZE, r * SQUARE_SIZE))

    screen.blit(sf.render("REPLAY ANALYSIS ENGINE", True, HIGHLIGHT), (BOARD_W + 15, 15))
    screen.blit(sf.render(f"Date: {archive['date']}", True, MUTED_CLR), (BOARD_W + 15, 40))
    screen.blit(sf.render(f"Step: {replay_move_idx} / {len(archive['moves'])}", True, TEXT_CLR), (BOARD_W + 15, 65))
    
    box = pygame.Rect(BOARD_W + 12, 95, SIDEBAR_WIDTH - 24, 295)
    pygame.draw.rect(screen, PANEL_BG, box, border_radius=4)
    lines = format_history_pairs(archive['san'])[-15:]
    for idx, line in enumerate(lines): 
        screen.blit(sf.render(line, True, MUTED_CLR), (box.x + 10, box.y + 10 + idx * 18))

    for r, txt in [(rep_prev_btn, "<- BACK"), (rep_next_btn, "FORWARD ->")]:
        pygame.draw.rect(screen, BTN_HOVER if r.collidepoint(mx, my) else BTN_BG, r, border_radius=4)
        t = sf.render(txt, True, TEXT_CLR)
        screen.blit(t, t.get_rect(center=r.center))
        
    pygame.draw.rect(screen, UI_BG, (0, BOARD_H, WIDTH, UI_HEIGHT))
    pygame.draw.rect(screen, BTN_HOVER if hud_action_btn.collidepoint(mx, my) else BTN_BG, hud_action_btn, border_radius=4)
    bt = f.render("EXIT TO ARCHIVES", True, TEXT_CLR)
    screen.blit(bt, bt.get_rect(center=hud_action_btn.center))

# ==============================================================================
# 4. MAIN STATE MANAGER CORE LOOP
# ==============================================================================
def main():
    global current_state, cfg_mins, cfg_inc, white_time, black_time, time_expired, manual_end_reason
    global selected_sq, legal_dests, move_history_san, promo_pending, promo_from, promo_to
    global selected_archive_idx, replay_move_idx, game_started_clock_active
    
    load_piece_images()
    f, sf = pygame.font.SysFont("Arial", 18, bold=True), pygame.font.SysFont("Arial", 13, bold=True)
    clock = pygame.time.Clock()

    while True:
        dt = clock.tick(30) / 1000.0
        game_over = board.is_game_over() or time_expired or manual_end_reason != ""

        # Incremental Active Game Clock Processing Slices
        if current_state == STATE_PLAYING:
            if not game_over and not promo_pending and game_started_clock_active:
                if board.turn == chess.WHITE:
                    white_time -= dt
                    if white_time <= 0: 
                        white_time, time_expired = 0.0, True
                        archive_completed_match("Black Wins on Time")
                else:
                    black_time -= dt
                    if black_time <= 0: 
                        black_time, time_expired = 0.0, True
                        archive_completed_match("White Wins on Time")
            
            caption = manual_end_reason if manual_end_reason else ("Out of Time!" if time_expired else (f"Result: {board.result()}" if board.is_game_over() else ("White's Turn" if board.turn == chess.WHITE else "Black's Turn")))
            if not game_started_clock_active and not game_over:
                caption = "White's Turn (Clock Paused)"
            pygame.display.set_caption(f"Chess Studio - {caption}")
            render_gameplay(f, sf, game_over)
            
        elif current_state == STATE_MENU:
            render_menu(f, sf)
        elif current_state == STATE_HISTORY_TAB:
            render_history_tab(f, sf)
        elif current_state == STATE_REPLAY:
            render_replay_mode(f, sf)

        pygame.display.flip()

        # Input Parsing Interrupt Router Engine
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
                
            # Keyboard Arrow Intercept Vectors
            elif event.type == pygame.KEYDOWN:
                if current_state == STATE_REPLAY:
                    archive = game_archives[selected_archive_idx]
                    if event.key == pygame.K_LEFT:
                        replay_move_idx = max(0, replay_move_idx - 1)
                    elif event.key == pygame.K_RIGHT:
                        replay_move_idx = min(len(archive['moves']), replay_move_idx + 1)
                    elif event.key == pygame.K_ESCAPE:
                        current_state = STATE_HISTORY_TAB
                        
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                x, y = pygame.mouse.get_pos()

                if current_state == STATE_MENU:
                    for idx, rect in enumerate(preset_rects):
                        if rect.collidepoint(x, y): cfg_mins, cfg_inc = presets[idx][:2]
                    if base_plus.collidepoint(x, y): cfg_mins = min(99, cfg_mins + 1)
                    elif base_minus.collidepoint(x, y): cfg_mins = max(1, cfg_mins - 1)
                    elif inc_plus.collidepoint(x, y): cfg_inc = min(99, cfg_inc + 1)
                    elif inc_minus.collidepoint(x, y): cfg_inc = max(0, cfg_inc - 1)
                    elif tab_btn.collidepoint(x, y): current_state = STATE_HISTORY_TAB
                    elif start_btn.collidepoint(x, y):
                        board.reset()
                        move_history_san.clear()
                        selected_sq = None
                        legal_dests.clear()
                        time_expired, manual_end_reason, promo_pending = False, "", False
                        game_started_clock_active = False  
                        white_time = black_time = float(cfg_mins * 60)
                        current_state = STATE_PLAYING

                elif current_state == STATE_HISTORY_TAB:
                    if back_btn.collidepoint(x, y): current_state = STATE_MENU
                    for item_rect, archive_idx in history_item_rects:
                        if item_rect.collidepoint(x, y):
                            selected_archive_idx = archive_idx
                            replay_move_idx = 0
                            current_state = STATE_REPLAY

                elif current_state == STATE_REPLAY:
                    archive = game_archives[selected_archive_idx]
                    if rep_prev_btn.collidepoint(x, y): replay_move_idx = max(0, replay_move_idx - 1)
                    elif rep_next_btn.collidepoint(x, y): replay_move_idx = min(len(archive['moves']), replay_move_idx + 1)
                    elif hud_action_btn.collidepoint(x, y): current_state = STATE_HISTORY_TAB

                elif current_state == STATE_PLAYING:
                    if promo_pending:
                        chosen = next((p for p, r in promo_rects.items() if r.collidepoint(x, y)), None)
                        if chosen:
                            m = chess.Move(promo_from, promo_to, promotion=chosen)
                            game_started_clock_active = True  
                            if board.turn == chess.WHITE: white_time += cfg_inc
                            else: black_time += cfg_inc
                            move_history_san.append(board.san(m))
                            board.push(m)
                            promo_pending = False
                            selected_sq = None
                            legal_dests.clear()
                            if board.is_game_over(): archive_completed_match(board.result())
                        continue

                    if not game_over:
                        if resign_btn.collidepoint(x, y):
                            manual_end_reason = "Black Wins (Resignation)" if board.turn == chess.WHITE else "White Wins (Resignation)"
                            archive_completed_match(manual_end_reason)
                            continue
                        elif draw_btn.collidepoint(x, y):
                            manual_end_reason = "Draw by Agreement"
                            archive_completed_match(manual_end_reason)
                            continue

                    # FIXED: Undo functionality has been removed; button acts purely as a main menu router post-game
                    if game_over and hud_action_btn.collidepoint(x, y):
                        current_state = STATE_MENU
                        continue

                    if x < BOARD_W and y < BOARD_H and not game_over:
                        sq = chess.square(x // SQUARE_SIZE, 7 - (y // SQUARE_SIZE))
                        if sq in legal_dests:
                            if any(m.from_square == selected_sq and m.to_square == sq and m.promotion for m in board.legal_moves):
                                promo_pending, promo_from, promo_to = True, selected_sq, sq
                            else:
                                m = chess.Move(selected_sq, sq)
                                game_started_clock_active = True  
                                if board.turn == chess.WHITE: white_time += cfg_inc
                                else: black_time += cfg_inc
                                move_history_san.append(board.san(m))
                                board.push(m)
                                if board.is_game_over(): archive_completed_match(board.result())
                            selected_sq = None
                            legal_dests.clear()
                        else:
                            p = board.piece_at(sq)
                            if p and p.color == board.turn:
                                selected_sq = sq
                                legal_dests = [m.to_square for m in board.legal_moves if m.from_square == selected_sq]
                            else: 
                                selected_sq = None
                                legal_dests.clear()

if __name__ == "__main__":
    main()
