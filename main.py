import pygame, cv2, mediapipe as mp, random, threading, time, sys

# ---------------- Config ----------------
SCREEN_WIDTH, SCREEN_HEIGHT = 800, 600
FPS = 60

hand_data = {
    "right": {"x": SCREEN_WIDTH//2, "y": SCREEN_HEIGHT//2, "thumb_up": False, "detected": False},
    "left": {"x": SCREEN_WIDTH//2, "y": SCREEN_HEIGHT//2, "thumb_up": False, "detected": False}
}
running_tracking = True
current_mode = None
level_selected = 1
highest_score = 0

# ---------------- Hand Tracking ----------------
def detect_thumb_up(hand_landmarks):
    tip_y = hand_landmarks.landmark[mp.solutions.hands.HandLandmark.THUMB_TIP].y
    mcp_y = hand_landmarks.landmark[mp.solutions.hands.HandLandmark.THUMB_MCP].y
    return tip_y < mcp_y

def hand_tracking_loop():
    global hand_data, running_tracking
    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(max_num_hands=2, min_detection_confidence=0.7, min_tracking_confidence=0.5)
    cap = cv2.VideoCapture(0)
    while running_tracking:
        ret, frame = cap.read()
        if not ret: 
            time.sleep(0.01)
            continue
        frame = cv2.flip(frame, 1)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = hands.process(rgb)
        
        # Reset detection status
        hand_data["right"]["detected"] = False
        hand_data["left"]["detected"] = False
        
        if result.multi_hand_landmarks and result.multi_handedness:
            for hand_landmarks, handedness in zip(result.multi_hand_landmarks, result.multi_handedness):
                label = handedness.classification[0].label.lower()
                wrist = hand_landmarks.landmark[mp_hands.HandLandmark.WRIST]
                cx, cy = int(wrist.x * SCREEN_WIDTH), int(wrist.y * SCREEN_HEIGHT)
                thumb_up = detect_thumb_up(hand_landmarks)
                hand_data[label] = {"x": cx, "y": cy, "thumb_up": thumb_up, "detected": True}
    cap.release()
    hands.close()

# ---------------- Game Classes ----------------
class Star:
    def __init__(self):
        self.x = random.randint(0, SCREEN_WIDTH)
        self.y = random.randint(0, SCREEN_HEIGHT)
        self.speed = random.uniform(1, 3)
        self.size = random.choice([1, 2])
    def update(self):
        self.y += self.speed
        if self.y > SCREEN_HEIGHT: 
            self.y = 0
            self.x = random.randint(0, SCREEN_WIDTH)
    def draw(self, surface): 
        pygame.draw.circle(surface, (255, 255, 255), (int(self.x), int(self.y)), self.size)

class Bullet:
    def __init__(self, x, y, dy, color, is_player):
        self.rect = pygame.Rect(x - 2, y, 4, 15)
        self.dy = dy
        self.color = color
        self.is_player = is_player
    def update(self): 
        self.rect.y += self.dy
    def draw(self, surface): 
        pygame.draw.rect(surface, self.color, self.rect)

class Explosion:
    def __init__(self, x, y): 
        self.x, self.y = x, y
        self.radius = 5
        self.max_radius = 30
        self.life = 15
    def update(self): 
        self.radius += (self.max_radius - self.radius) * 0.2
        self.life -= 1
    def draw(self, surface):
        if self.life > 0:
            alpha = max(0, int((self.life / 15.0) * 255))
            color = (255, 165, 0, alpha)
            temp = pygame.Surface((self.max_radius * 2, self.max_radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(temp, color, (self.max_radius, self.max_radius), int(self.radius))
            surface.blit(temp, (int(self.x - self.max_radius), int(self.y - self.max_radius)))

class Player:
    def __init__(self):
        self.width, self.height = 50, 40
        self.rect = pygame.Rect(SCREEN_WIDTH//2 - 25, SCREEN_HEIGHT - 60, self.width, self.height)
        self.health = 20
        self.max_health = 20
        self.shoot_cooldown = 0
    def draw(self, surface):
        points = [
            (self.rect.centerx, self.rect.top),
            (self.rect.right, self.rect.bottom),
            (self.rect.centerx, self.rect.bottom - 10),
            (self.rect.left, self.rect.bottom)
        ]
        pygame.draw.polygon(surface, (0, 255, 255), points)
    def update(self, keys):
        move_x = 0
        if keys[pygame.K_LEFT]: move_x -= 10
        if keys[pygame.K_RIGHT]: move_x += 10
        
        # Hand tracking movement
        hands_detected = 0
        total_x = 0
        if hand_data["left"]["detected"]:
            hands_detected += 1
            total_x += hand_data["left"]["x"]
        if hand_data["right"]["detected"]:
            hands_detected += 1
            total_x += hand_data["right"]["x"]
            
        if hands_detected > 0:
            avg_x = total_x // hands_detected
            self.rect.x += (avg_x - self.rect.centerx) * 0.2
            
        self.rect.x += move_x
        self.rect.clamp_ip(pygame.Rect(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT))
        if self.shoot_cooldown > 0: self.shoot_cooldown -= 1

class Enemy:
    def __init__(self, y_offset=0, is_boss=False, boss_type=None, speed_multiplier=1.0):
        self.is_boss = is_boss
        if not is_boss:
            self.width, self.height = 40, 35
            self.rect = pygame.Rect(random.randint(0, SCREEN_WIDTH - self.width), -random.randint(50, 150) - y_offset, self.width, self.height)
            self.health = 2
            self.speed_y = random.uniform(0.5, 1.5) * speed_multiplier
            self.speed_x = random.uniform(0.5, 1.0) * speed_multiplier
            self.direction = random.choice([-1, 1])
            self.shoot_cooldown = random.randint(60, 120)
        else:
            self.boss_type = boss_type
            if boss_type == "Level5": 
                self.width, self.height = 70, 60
                self.rect = pygame.Rect(SCREEN_WIDTH//2 - 35, 50, self.width, self.height)
                self.health = 40
            elif boss_type == "Level10": 
                self.width, self.height = 100, 80
                self.rect = pygame.Rect(SCREEN_WIDTH//2 - 50, 50, self.width, self.height)
                self.health = 50
            self.speed_x = 2
            self.direction = 1
            self.attack_timer = 0
            self.attack_phase = None
            self.beam_active = False
            self.split_bullets = []
            
    def draw(self, surface):
        color = (255, 50, 50) if not self.is_boss else (255, 0, 255)
        points = [
            (self.rect.centerx, self.rect.bottom),
            (self.rect.left, self.rect.top),
            (self.rect.centerx, self.rect.top + 10),
            (self.rect.right, self.rect.top)
        ]
        pygame.draw.polygon(surface, color, points)
        
        # Draw Boss Health
        if self.is_boss:
            max_hp = 40 if self.boss_type == "Level5" else 50
            hp_ratio = max(0, self.health / max_hp)
            pygame.draw.rect(surface, (255, 0, 0), (self.rect.left, self.rect.top - 15, self.width, 5))
            pygame.draw.rect(surface, (0, 255, 0), (self.rect.left, self.rect.top - 15, self.width * hp_ratio, 5))
            
        # Draw Beam
        if self.is_boss and self.beam_active:
            beam_rect = pygame.Rect(self.rect.centerx - 10, self.rect.bottom, 20, SCREEN_HEIGHT)
            pygame.draw.rect(surface, (255, 255, 0), beam_rect)
            
    def update(self, player, bullets):
        if not self.is_boss:
            self.rect.y += self.speed_y
            self.rect.x += self.speed_x * self.direction
            if self.rect.left <= 0 or self.rect.right >= SCREEN_WIDTH: 
                self.direction *= -1
            if self.rect.centerx < player.rect.centerx: self.rect.x += 0.5
            elif self.rect.centerx > player.rect.centerx: self.rect.x -= 0.5
            
            if self.shoot_cooldown > 0:
                self.shoot_cooldown -= 1
            else:
                bullets.append(Bullet(self.rect.centerx, self.rect.bottom, 5, (255, 50, 50), False))
                self.shoot_cooldown = random.randint(60, 120)
        else:
            if self.rect.left <= 0: self.direction = 1
            elif self.rect.right >= SCREEN_WIDTH: self.direction = -1
            self.rect.x += self.speed_x * self.direction
            
            # Boss attacks
            if self.boss_type == "Level5":
                if self.attack_timer <= 0: 
                    self.beam_active = True
                    self.attack_timer = FPS * 2
                else: 
                    self.attack_timer -= 1
                if self.attack_timer <= FPS: # active for 1 second, cooldown for 1 second
                    self.beam_active = False
            elif self.boss_type == "Level10":
                if self.attack_timer <= 0 and not self.split_bullets:
                    choice = random.choice(["split", "beam"])
                    self.attack_phase = choice
                    if choice == "split":
                        for _ in range(2):
                            for i in range(5):
                                dx = random.randint(-3, 3)
                                dy = random.randint(4, 6)
                                self.split_bullets.append(Bullet(self.rect.centerx + dx * 10, self.rect.bottom, dy, (255, 255, 0), False))
                                bullets.extend(self.split_bullets)
                                self.split_bullets = []
                    elif choice == "beam": 
                        self.beam_active = True
                    self.attack_timer = FPS * 2
                else: 
                    self.attack_timer -= 1
                if self.attack_timer <= FPS: 
                    self.beam_active = False

# ------------------- Main Game -------------------
def draw_text(surface, text, font, color, x, y, center=False):
    img = font.render(text, True, color)
    rect = img.get_rect()
    if center:
        rect.center = (x, y)
    else:
        rect.topleft = (x, y)
    surface.blit(img, rect)

def main():
    global running_tracking, current_mode, level_selected, highest_score
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("Hand Tracking Space Shooter")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("Arial", 24)
    big_font = pygame.font.SysFont("Arial", 64, bold=True)
    
    threading.Thread(target=hand_tracking_loop, daemon=True).start()
    stars = [Star() for _ in range(100)]

    state = "LOBBY"
    player = Player()
    enemies = []
    bullets = []
    explosions = []
    score = 0
    wave_index = 0
    level_enemies_total = 0
    enemies_spawned = 0
    enemies_killed = 0
    missed_ships = 0
    endless_speed_mult = 1.0

    while True:
        keys = pygame.key.get_pressed()
        for event in pygame.event.get():
            if event.type == pygame.QUIT: 
                running_tracking = False
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if state == "LOBBY":
                    if event.key == pygame.K_1: 
                        current_mode = "ENDLESS"
                        state = "PLAYING"
                        player = Player()
                        enemies = []
                        bullets = []
                        explosions = []
                        score = 0
                        missed_ships = 0
                        endless_speed_mult = 1.0
                        wave_index = 0
                    elif event.key == pygame.K_2: 
                        state = "LEVEL_SELECT"
                elif state == "LEVEL_SELECT":
                    if pygame.K_1 <= event.key <= pygame.K_9: 
                        level_selected = event.key - pygame.K_0
                        state = "LEVEL_START"
                    elif event.key == pygame.K_0: 
                        level_selected = 10
                        state = "LEVEL_START"
                    elif event.key == pygame.K_ESCAPE:
                        state = "LOBBY"
                elif state in ["LEVEL_CLEARED", "GAME_OVER"]:
                    if event.key == pygame.K_ESCAPE:
                        state = "LOBBY"
                    elif event.key == pygame.K_r:
                        if current_mode == "ENDLESS":
                            state = "PLAYING"
                            player = Player()
                            enemies = []
                            bullets = []
                            explosions = []
                            score = 0
                            missed_ships = 0
                            endless_speed_mult = 1.0
                            wave_index = 0
                        else:
                            state = "LEVEL_START"
                elif state == "PLAYING" and event.key == pygame.K_ESCAPE:
                    state = "LOBBY"

        screen.fill((0, 0, 20))
        for s in stars: 
            s.update()
            s.draw(screen)

        if state == "LOBBY":
            draw_text(screen, "SPACE SHOOTER", big_font, (255, 255, 255), SCREEN_WIDTH//2, 150, center=True)
            draw_text(screen, "1: Endless Mode", font, (0, 255, 255), SCREEN_WIDTH//2, 300, center=True)
            draw_text(screen, "2: Level Mode", font, (0, 255, 255), SCREEN_WIDTH//2, 350, center=True)
            draw_text(screen, f"Highest Score: {highest_score}", font, (255, 255, 0), SCREEN_WIDTH//2, 450, center=True)

        elif state == "LEVEL_SELECT":
            draw_text(screen, "SELECT LEVEL", big_font, (255, 255, 255), SCREEN_WIDTH//2, 150, center=True)
            draw_text(screen, "Press 1-9 for Levels 1-9", font, (0, 255, 255), SCREEN_WIDTH//2, 300, center=True)
            draw_text(screen, "Press 0 for Level 10 (Ultimate Boss)", font, (255, 50, 50), SCREEN_WIDTH//2, 350, center=True)
            draw_text(screen, "ESC to return", font, (150, 150, 150), SCREEN_WIDTH//2, 450, center=True)

        elif state == "LEVEL_START":
            current_mode = "LEVEL"
            player = Player()
            enemies = []
            bullets = []
            explosions = []
            score = 0
            missed_ships = 0
            enemies_spawned = 0
            enemies_killed = 0
            wave_index = 0
            
            if level_selected == 5:
                enemies.append(Enemy(is_boss=True, boss_type="Level5"))
                level_enemies_total = 1
            elif level_selected == 10:
                enemies.append(Enemy(is_boss=True, boss_type="Level10"))
                level_enemies_total = 1
            else:
                level_enemies_total = level_selected * 10
                
            state = "PLAYING"

        elif state == "PLAYING":
            # Wave Management
            if current_mode == "ENDLESS":
                if len(enemies) == 0:
                    wave_index += 1
                    endless_speed_mult += 0.1
                    for i in range(2 + wave_index // 2):
                        enemies.append(Enemy(y_offset=i*60, speed_multiplier=endless_speed_mult))
            elif current_mode == "LEVEL":
                if level_selected not in [5, 10]:
                    if len(enemies) == 0 and enemies_spawned < level_enemies_total:
                        wave_index += 1
                        spawn_count = min(random.randint(2, 3), level_enemies_total - enemies_spawned)
                        for i in range(spawn_count):
                            enemies.append(Enemy(y_offset=i*60))
                        enemies_spawned += spawn_count
                    elif len(enemies) == 0 and enemies_spawned >= level_enemies_total:
                        state = "LEVEL_CLEARED"
                else:
                    if len(enemies) == 0:
                        state = "LEVEL_CLEARED"

            # Player update & draw
            player.update(keys)
            player.draw(screen)

            # Shooting
            hands_shooting = (hand_data["left"]["thumb_up"] or hand_data["right"]["thumb_up"])
            if (hands_shooting or keys[pygame.K_SPACE]) and player.shoot_cooldown <= 0:
                bullets.append(Bullet(player.rect.centerx, player.rect.top, -15, (0, 255, 255), True))
                player.shoot_cooldown = 10

            # Bullets update
            for b in bullets[:]:
                b.update()
                b.draw(screen)
                if b.rect.bottom < 0 or b.rect.top > SCREEN_HEIGHT:
                    bullets.remove(b)
                    continue

                # Bullet collision with player
                if not b.is_player and b.rect.colliderect(player.rect):
                    player.health -= 1
                    bullets.remove(b)
                    explosions.append(Explosion(b.rect.centerx, b.rect.centery))
                    if player.health <= 0:
                        state = "GAME_OVER"
                        explosions.append(Explosion(player.rect.centerx, player.rect.centery))
                    continue

                # Bullet collision with enemies
                if b.is_player:
                    for e in enemies[:]:
                        if b.rect.colliderect(e.rect):
                            e.health -= 1
                            if b in bullets:
                                bullets.remove(b)
                            explosions.append(Explosion(b.rect.centerx, b.rect.centery))
                            if e.health <= 0:
                                explosions.append(Explosion(e.rect.centerx, e.rect.centery))
                                enemies.remove(e)
                                score += 10 if not e.is_boss else 1000
                                if current_mode == "LEVEL":
                                    enemies_killed += 1
                            break

            # Enemies update
            for e in enemies[:]:
                e.update(player, bullets)
                e.draw(screen)
                if not e.is_boss and e.rect.top > SCREEN_HEIGHT:
                    enemies.remove(e)
                    missed_ships += 1
                    
                # Collision with player
                if e.rect.colliderect(player.rect):
                    player.health -= 2
                    explosions.append(Explosion(e.rect.centerx, e.rect.centery))
                    if e in enemies:
                        enemies.remove(e)
                    if player.health <= 0:
                        state = "GAME_OVER"
                        explosions.append(Explosion(player.rect.centerx, player.rect.centery))
                
                # Boss beam collision
                if e.is_boss and e.beam_active:
                    beam_rect = pygame.Rect(e.rect.centerx - 10, e.rect.bottom, 20, SCREEN_HEIGHT)
                    if beam_rect.colliderect(player.rect):
                        player.health -= 0.5  # rapid damage while in beam
                        if player.health <= 0:
                            state = "GAME_OVER"
                            explosions.append(Explosion(player.rect.centerx, player.rect.centery))

            # Explosions
            for ex in explosions[:]:
                ex.update()
                ex.draw(screen)
                if ex.life <= 0:
                    explosions.remove(ex)

            # HUD
            draw_text(screen, f"Score: {score}", font, (255, 255, 255), 10, 10)
            if current_mode == "LEVEL" and level_selected not in [5, 10]:
                draw_text(screen, f"Level {level_selected} | Enemies: {enemies_killed}/{level_enemies_total}", font, (255, 255, 255), 10, 40)
            elif current_mode == "LEVEL":
                draw_text(screen, f"Level {level_selected} BOSS", font, (255, 50, 50), 10, 40)
            else:
                draw_text(screen, f"Endless Wave: {wave_index}", font, (255, 255, 255), 10, 40)
                
            draw_text(screen, f"Missed: {missed_ships}", font, (255, 100, 100), 10, 70)
            
            # Player Health Bar
            hp_ratio = max(0, player.health / player.max_health)
            pygame.draw.rect(screen, (255, 0, 0), (SCREEN_WIDTH - 210, 10, 200, 20))
            pygame.draw.rect(screen, (0, 255, 0), (SCREEN_WIDTH - 210, 10, 200 * hp_ratio, 20))
            draw_text(screen, f"HP: {int(player.health)}", font, (255, 255, 255), SCREEN_WIDTH - 105, 20, center=True)

            if score > highest_score:
                highest_score = score

        elif state == "GAME_OVER":
            draw_text(screen, "GAME OVER", big_font, (255, 50, 50), SCREEN_WIDTH//2, 200, center=True)
            draw_text(screen, f"Final Score: {score}", font, (255, 255, 255), SCREEN_WIDTH//2, 300, center=True)
            draw_text(screen, "Press R to Replay or ESC for Lobby", font, (150, 150, 150), SCREEN_WIDTH//2, 400, center=True)

        elif state == "LEVEL_CLEARED":
            draw_text(screen, "LEVEL CLEARED!", big_font, (50, 255, 50), SCREEN_WIDTH//2, 200, center=True)
            draw_text(screen, f"Score: {score}", font, (255, 255, 255), SCREEN_WIDTH//2, 300, center=True)
            draw_text(screen, "Press R to Replay or ESC for Lobby", font, (150, 150, 150), SCREEN_WIDTH//2, 400, center=True)

        pygame.display.flip()
        clock.tick(FPS)

if __name__ == "__main__": 
    main()
