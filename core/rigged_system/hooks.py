from core.rigged_system.engine import determine_rigged_outcome

def intercept_tower_pick(user_id, bet_amount, game_state, current_floor, col_clicked):
    """
    Called exactly when the user picks a tile in Tower.
    Dynamically modifies the grid for that floor if the outcome is rigged.
    Returns the boolean value (True if safe, False if mine) of the picked tile.
    """
    outcome = determine_rigged_outcome(user_id, bet_amount, 'tower')
    
    grid_row = game_state['grid'][current_floor]
    currently_safe = grid_row[col_clicked]
    
    if outcome == 'loss' and currently_safe:
        # We need to force a loss, but the tile they picked is safe.
        # Find a snake (False) in the row and swap it.
        try:
            snake_idx = grid_row.index(False)
            grid_row[col_clicked], grid_row[snake_idx] = grid_row[snake_idx], grid_row[col_clicked]
        except ValueError:
            pass # No snakes on this floor? Unlikely, but fallback to fair.
            
    elif outcome == 'win' and not currently_safe:
        # We need to force a win, but the tile they picked is a snake.
        # Find a safe spot (True) in the row and swap it.
        try:
            safe_idx = grid_row.index(True)
            grid_row[col_clicked], grid_row[safe_idx] = grid_row[safe_idx], grid_row[col_clicked]
        except ValueError:
            pass # No safe spots? Fallback.
            
    return grid_row[col_clicked]

def intercept_mines_pick(user_id, bet_amount, game_instance, row, col):
    """
    Called exactly before resolving a tile click in Mines.
    Dynamically moves mines if the outcome is rigged.
    """
    outcome = determine_rigged_outcome(user_id, bet_amount, 'mines')
    
    is_mine_currently = (row, col) in game_instance.mines_positions
    
    if outcome == 'loss' and not is_mine_currently:
        # Move a mine to (row, col)
        # Find a mine that hasn't been opened yet and move it here
        for mine in list(game_instance.mines_positions):
            if mine not in game_instance.opened_tiles and mine != (row, col):
                game_instance.mines_positions.remove(mine)
                game_instance.mines_positions.add((row, col))
                break
                
    elif outcome == 'win' and is_mine_currently:
        # Move the mine away from (row, col)
        # Find a safe tile that hasn't been opened yet
        for r in range(game_instance.grid_size):
            for c in range(game_instance.grid_size):
                candidate = (r, c)
                if candidate not in game_instance.opened_tiles and candidate not in game_instance.mines_positions:
                    game_instance.mines_positions.remove((row, col))
                    game_instance.mines_positions.add(candidate)
                    return  # Successfully moved

def intercept_blackjack_deck(user_id, bet_amount, normal_deck):
    """
    Called after generating a normal shuffled deck in Blackjack.
    If the outcome is rigged, we manipulate the top of the deck to guarantee a win or loss.
    Cards are drawn from the end of the list (pop()).
    """
    outcome = determine_rigged_outcome(user_id, bet_amount, 'blackjack')
    
    if outcome == 'fair':
        return normal_deck
        
    def extract_card(deck, values):
        for i, c in enumerate(deck):
            if c['value'] in values:
                return deck.pop(i)
        return deck.pop() # fallback
        
    rigged_deck = normal_deck.copy()
    
    if outcome == 'win':
        # Force player blackjack: Player gets A + 10, Dealer gets 10 + 6
        # Deal order (using pop()): Player 1, Dealer 1, Player 2, Dealer 2
        # So top of deck (end of list) must be: [..., Dealer 2, Player 2, Dealer 1, Player 1]
        p1 = extract_card(rigged_deck, ['A'])
        d1 = extract_card(rigged_deck, ['10', 'J', 'Q', 'K'])
        p2 = extract_card(rigged_deck, ['10', 'J', 'Q', 'K'])
        d2 = extract_card(rigged_deck, ['6'])
        
        rigged_deck.extend([d2, p2, d1, p1])
        
    elif outcome == 'loss':
        # Force dealer blackjack or strong 20: Dealer gets 10 + 10, Player gets 10 + 6 (16, bad hand)
        # Next card to pop (if player hits) is a 10 (bust).
        p1 = extract_card(rigged_deck, ['10', 'J', 'Q', 'K'])
        d1 = extract_card(rigged_deck, ['10', 'J', 'Q', 'K'])
        p2 = extract_card(rigged_deck, ['6'])
        d2 = extract_card(rigged_deck, ['10', 'J', 'Q', 'K'])
        hit_card = extract_card(rigged_deck, ['10', 'J', 'Q', 'K'])
        
        rigged_deck.extend([hit_card, d2, p2, d1, p1])
        
    return rigged_deck

