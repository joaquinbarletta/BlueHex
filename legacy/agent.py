import random
import time
import math
import numpy as np
import heapq

HEX_DIRS = [(0, 1), (0, -1), (1, 0), (-1, 0), (1, -1), (-1, 1)]

BRIDGE_PATTERNS = [ ]
for i in range(len(HEX_DIRS)):
    for j in range(i+1 , len(HEX_DIRS)):
        distRow1, distCol1 = HEX_DIRS[i]
        distRow2, distCol2 = HEX_DIRS[j]
        bridgeRow, bridgeCol = distRow1 + distRow2 , distCol1 + distCol2

        if (bridgeRow , bridgeCol) in HEX_DIRS or (bridgeRow == 0  and bridgeCol==0) : continue
        BRIDGE_PATTERNS.append(((bridgeRow , bridgeCol)
                                , (distRow1, distCol1) 
                                , (distRow2, distCol2)))

class UnionFind:
    
    """
    Union-Find for detecting winning paths in Hex.
    
    Optimizations:
    - Path Compression: Makes future searches faster by shortening paths to root
    - Union by Rank: Always merges smaller trees into bigger ones to keep depth low
    
    Convention:
    - Player +1 wins by connecting LEFT edge to RIGHT edge
    - Player -1 wins by connecting TOP edge to BOTTOM edge"""
    
    def __init__(self, size):
        self.size = size
        self.TOP = size * size
        self.BOTTOM = size * size + 1
        self.parent = list(range(size * size + 2))
        self.rank = [0] * (size * size +2 )

    def find(self, x):
        """Find the root of the set containing x (with path compression).
        
        Path compression: After finding root, shortcuts all nodes to point
        directly to the root. This makes future find() calls much faster.
        """

        root = x 
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:
            nextX = self.parent[x]
            self.parent[x] = root
            x = nextX
        return root

    def union(self, x, y):
        """
        Merge two sets using union by rank.
        
        Union by rank: Always attach the smaller tree to the larger tree.
        This keeps the tree balanced and shallow, ensuring O(log n) depth.
        """
        rx, ry = self.find(x), self.find(y)
        if rx == ry:
            return
        if self.rank[rx] < self.rank[ry]:
            self.parent[rx] = ry
        elif self.rank[rx] > self.rank[ry]:
            self.parent[ry] = rx
        else:
            self.parent[ry] = rx
            self.rank[rx] += 1

    def isWinner(self):
        """
        Check if TOP and BOTTOM are connected (winning condition)
        """
        return self.find(self.TOP) == self.find(self.BOTTOM)

    def copy(self):
        """
        Create a deep copy of this UnionFind structure.
        """
        newUF = UnionFind.__new__(UnionFind)
        newUF.size = self.size
        newUF.TOP = self.TOP
        newUF.BOTTOM = self.BOTTOM
        newUF.parent = self.parent[:]
        newUF.rank = self.rank[:]
        return newUF
    
class NodeMC:
    """
    Node in the Monte Carlo Tree Search tree.
    
    Stores game state, search statistics, and tree structure.
    
    Attributes:
        board: Current game state
        playerToMove: Who plays from this node (1 or -1)
        wins: Victories for -playerToMove from this node
        sims: Total simulations run from this node
        terminalWinner: 0=not terminal, 1=player 1 won, -1=player -1 won
        notExploredActions: Candidate moves not yet expanded
    
    Note on 'wins': Counted from perspective of the player who MADE the move
    to reach this node, not the player about to move.
    """

    
    def __init__(self, board, playerToMove,candidateActions ,ufP1, ufP2, prevAction=None, father=None, terminalWinner=0):
        self.board = board
        self.playerToMove = playerToMove
        self.prevAction = prevAction
        self.children = []
        self.father = father
        self.wins = 0
        self.sims = 0
        self.terminalWinner = terminalWinner
        self.notExploredActions = candidateActions if terminalWinner == 0 else []
        self.ufP2 = ufP2
        self.ufP1 = ufP1
        self.raveWins = {}
        self.raveSims = {}

    def isFullyExpanded(self):
        """
        True if all possible children have been created.
        """
        return len(self.notExploredActions) == 0

    def isTerminal(self):
        """
        True if the game is over at this node (someone won or no moves left).
        """
        return self.terminalWinner != 0 or (len(self.notExploredActions) == 0 and len(self.children) == 0)


class LegacyBlueHexAgent:
    """
    Hex agent using MCTS with RAVE and Dijkstra-based heuristic.
    
    Architecture:
    - Pre-MCTS tactics: immediate win detection, blocking, bridge defense
    - MCTS with UCB1 + RAVE for selection
    - Random rollouts with incremental Union-Find for fast win detection
    - Dijkstra heuristic to prioritize initial candidate expansion order
    
    Key optimizations:
    - Incremental UF (copy + apply) instead of full rebuild per state
    - Candidate filtering: only cells adjacent to existing pieces + bridge distance
    - RAVE (AMAF) statistics to accelerate learning with few simulations
    - Bridge patterns generated programmatically from HEX_DIRS for consistency
    """

    C_EXPLORE = 1.0 #constant used for ucb1 formula

    def __init__(self):
        pass

    def cloneBoard(self, board):
        """
        Create a mutable copy of the board (handles both np.ndarray and list-of-lists).
        """
        if isinstance(board, np.ndarray): return board.copy()
        return [row[:] for row in board]

    def buildUF(self, board, player):
        """
        Build Union-Find connectivity from scratch for the given player
        """
        size = len(board)
        uf = UnionFind(size)
        
        for row in range(size):
            for col in range(size):
                if board[row][col] != player:
                    continue

                currCell = row*size + col

                if player == 1: 
                    if col == 0:
                        uf.union(currCell, uf.TOP)
                    if col == size - 1:
                        uf.union(currCell, uf.BOTTOM)
                else: 
                    if row == 0:
                        uf.union(currCell, uf.TOP)
                    if row == size - 1:
                        uf.union(currCell, uf.BOTTOM)

                
                for dr, dc in HEX_DIRS:
                    nr, nc = row + dr, col + dc
                    if 0 <= nr < size and 0 <= nc < size and board[nr][nc] == player:
                        uf.union(currCell, nr * size + nc)

        return uf
    
    def saveBridge(self, board, player):
        """
        Detect if opponent invaded a bridge carrier; return forced response or None.
        """
        size = len(board)
        for r in range(size):
            for c in range(size):
                if board[r][c] != player:
                    continue
                for (dr2, dc2), (dra, dca), (drb, dcb) in BRIDGE_PATTERNS:
                    r2, c2 = r + dr2, c + dc2
                    ra, ca = r + dra, c + dca
                    rb, cb = r + drb, c + dcb
                    if not (0 <= r2 < size and 0 <= c2 < size): continue
                    if not (0 <= ra < size and 0 <= ca < size): continue
                    if not (0 <= rb < size and 0 <= cb < size): continue
                    if board[r2][c2] != player: continue
       
                    if board[ra][ca] == -player and board[rb][cb] == 0:
                        return rb * size + cb
           
                    if board[rb][cb] == -player and board[ra][ca] == 0:
                        return ra * size + ca
        return None
    def dijkstra(self, board, player, size):
        """
        Compute minimum edge-to-edge distance for player using Dijkstra.
        """
        dist = [[float('inf')] * size for _ in range(size)]
        heap = []

        for i in range(size):
            if player == 1:
                row, col = i, 0
            else:
                row, col = 0, i
            if board[row][col] == -player:
                continue
            cost = 0 if board[row][col] == player else 1
            dist[row][col] = cost
            heapq.heappush(heap, (cost, row, col))

        while heap:
            d, row, col = heapq.heappop(heap)
            if d > dist[row][col]:
                continue
            for dr, dc in HEX_DIRS:
                r, c = row + dr, col + dc
                if 0 <= r < size and 0 <= c < size and board[r][c] != -player:
                    nd = d + (0 if board[r][c] == player else 1)
                    if nd < dist[r][c]:
                        dist[r][c] = nd
                        heapq.heappush(heap, (nd, r, c))

        best = float('inf')
        for i in range(size):
            if player == 1:
                row, col = i, size - 1
            else:
                row, col = size - 1, i
            if dist[row][col] < best:
                best = dist[row][col]
        return best

    def dijkstraScore(self, board, action, size):
        """
        Score a candidate move by how much it improves P1's Dijkstra advantage.
        
        Temporarily places a P1 stone, computes both distances, then undoes
        """
        row, col = divmod(action, size)
        board[row][col] = 1
        d1 = self.dijkstra(board, 1, size)
        dp2 = self.dijkstra(board, -1, size)
        board[row][col] = 0
        if d1 == 0:
            return 1000
        if dp2 == float('inf'):
            return 500
        return dp2 - d1
    
    def applyMoveToUF(self, uf, board, player, row, col):
        """
        Incrementally update UF after placing a stone. Returns True if player wins.
        """

        size = len(board)
        pos = row * size + col

        if player == 1: 
            if col == 0:
                uf.union(pos, uf.TOP)
            if col == size - 1:
                uf.union(pos, uf.BOTTOM)
        else:  
            if row == 0:
                uf.union(pos, uf.TOP)
            if row == size - 1:
                uf.union(pos, uf.BOTTOM)

        for dr, dc in HEX_DIRS:
            nr, nc = row + dr, col + dc
            if 0 <= nr < size and 0 <= nc < size and board[nr][nc] == player:
                uf.union(pos, nr * size + nc)

        return uf.isWinner()

    def candidateActions(self, board, player):
        """
        Generate candidate moves: empty cells adjacent to any piece + bridge distance from own pieces
        """
        size = len(board)
        candidates = set()
        occupiedFound = False

        for row in range(size):
            for col in range(size):
                if board[row][col] != 0:
                    occupiedFound = True
            
                    for dr, dc in HEX_DIRS:
                        nr, nc = row + dr, col + dc
                        if 0 <= nr < size and 0 <= nc < size and board[nr][nc] == 0:
                            candidates.add(nr * size + nc)
                    
                    if board[row][col] == player:
                        for (dr2, dc2), _, _ in BRIDGE_PATTERNS:
                            nr, nc = row + dr2, col + dc2
                            if 0 <= nr < size and 0 <= nc < size and board[nr][nc] == 0:
                                candidates.add(nr * size + nc)

        if not occupiedFound:
            center = size // 2
            return [center * size + center]

        return list(candidates) if candidates else [
            r * size + c for r in range(size) for c in range(size) if board[r][c] == 0
        ]   
    
    def childUCB1(self, node):
        """
        Select best child using UCB1 + RAVE blend.
        
        Formula: Q = (1-β)·Q_ucb + β·Q_rave + C·√(ln(N)/n)
        where β = √(K/(3N+K)) decays RAVE influence as visits increase.
        """

        bestVal = -float('inf')
        bestChild = None
        K = 1000
        logN = math.log(node.sims) if node.sims > 0 else 0.0

        for child in node.children:
            if child.sims == 0:
                return child

            q_ucb = child.wins / child.sims
            explore = self.C_EXPLORE * math.sqrt(logN / child.sims)

            action = child.prevAction
            rs = node.raveSims.get(action, 0)
            if rs > 0:
                q_rave = node.raveWins[action] / rs
                beta = math.sqrt(K / (3.0 * node.sims + K))
                q = (1.0 - beta) * q_ucb + beta * q_rave
            else:
                q = q_ucb

            ucb = q + explore
            if ucb > bestVal:
                bestVal = ucb
                bestChild = child

        return bestChild

    def selection(self, node):
        """
        Descend tree following UCB1+RAVE until reaching an expandable node.
        """
        while node.isFullyExpanded() and not node.isTerminal():
            node = self.childUCB1(node)
        return node
    
    def expansion(self, node):
        """
        Expand one random untried action, creating a new child node with incremental UF.
        """
        idx = random.randrange(len(node.notExploredActions))
        action = node.notExploredActions.pop(idx)

        exploredBoard = self.cloneBoard(node.board)
        size = len(exploredBoard)
        row = action // size
        col = action % size

        player = node.playerToMove
        exploredBoard[row][col] = player

        newUfP1 = node.ufP1.copy()
        newUfP2 = node.ufP2.copy()

        if player == 1:
            won = self.applyMoveToUF(newUfP1, exploredBoard, 1, row, col)
            terminalWinner = 1 if won else 0
        else:
            won = self.applyMoveToUF(newUfP2, exploredBoard, -1, row, col)
            terminalWinner = -1 if won else 0

        child = NodeMC(
            board=exploredBoard,
            playerToMove=-player,
            candidateActions=self.candidateActions(exploredBoard, -player),
            ufP1=newUfP1,
            ufP2=newUfP2,
            prevAction=action,
            father=node,
            terminalWinner=terminalWinner
        )
        node.children.append(child)
        return child
    
    def simulation(self, node):
        """
        Random rollout until game ends. Returns (winner, actionsP1, actionsp2) for RAVE.
        """
        if node.terminalWinner != 0:
            return node.terminalWinner, set(), set()

        board = self.cloneBoard(node.board)
        ufP1 = node.ufP1.copy()
        ufP2 = node.ufP2.copy()
        currPlayer = node.playerToMove
        size = len(board)

        emptyCells = []
        for r in range(size):
            for c in range(size):
                if board[r][c] == 0:
                    emptyCells.append(r * size + c)

        random.shuffle(emptyCells)

        actionsP1 = set()
        actionsP2 = set()

        for action in emptyCells:
            row, col = divmod(action, size)
            board[row][col] = currPlayer

            if currPlayer == 1:
                actionsP1.add(action)
                if self.applyMoveToUF(ufP1, board, 1, row, col):
                    return 1, actionsP1, actionsP2
            else:
                actionsP2.add(action)
                if self.applyMoveToUF(ufP2, board, -1, row, col):
                    return -1, actionsP1, actionsP2

            currPlayer = -currPlayer

        return 0, actionsP1, actionsP2

    def backpropagation(self, node, winner, actionsP1, actionsP2):
        """
        Update wins/sims up to root. Also update RAVE stats for all actions played.
        """
        while node is not None:
            node.sims += 1
            if winner == -node.playerToMove:
                node.wins += 1

            rave_actions = actionsP1 if node.playerToMove == 1 else actionsP2
            wonForMover = (winner == node.playerToMove)
            for a in rave_actions:
                if a in node.raveSims:
                    node.raveSims[a] += 1
                else:
                    node.raveSims[a] = 1
                    node.raveWins[a] = 0
                if wonForMover:
                    node.raveWins[a] += 1

            node = node.father

    def winningMoveWithUF(self, board, player, baseUf):
        """
        Check if player can win in one move using pre-built UF. Returns action or None.
        """
        size = len(board)
        for row in range(size):
            for col in range(size):
                if board[row][col] == 0:
                    trialUF = baseUf.copy()
                    if self.applyMoveToUF(trialUF, board, player, row, col):
                        return row * size + col
        return None

    def action(self, board):
        """
        Main entry point. Tries tactics first, then runs MCTS with RAVE for best move.
        """
        size = len(board)
        ufP1 = self.buildUF(board, 1)
        ufP2 = self.buildUF(board, -1)

        win = self.winningMoveWithUF(board, 1, ufP1)
        if win is not None:
            return win

        block = self.winningMoveWithUF(board, -1, ufP2)
        if block is not None:
            return block

        save = self.saveBridge(board, 1)
        if save is not None:
            return save

        root = NodeMC(
            board=self.cloneBoard(board),
            playerToMove=1,
            candidateActions=self.candidateActions(board, 1),
            ufP1=ufP1,
            ufP2=ufP2,
            terminalWinner=0
        )
        root.notExploredActions.sort(key=lambda a: self.dijkstraScore(board, a, size))

        deadline = time.time() + 9.0
        iterations = 0
       
        while time.time() < deadline:
            node = self.selection(root)
            if not node.isTerminal() and not node.isFullyExpanded():
                node = self.expansion(node)
            winner, actionsP1, actionsP2 = self.simulation(node)
            self.backpropagation(node, winner, actionsP1, actionsP2)
            iterations += 1
           
        if not root.children:
            for r in range(size):
                for c in range(size):
                    if board[r][c] == 0:
                        return r * size + c

        bestChild = max(root.children, key=lambda c: c.sims)
        return bestChild.prevAction

    def __str__(self):
        return "BlueHex"

    def reset(self):
        pass