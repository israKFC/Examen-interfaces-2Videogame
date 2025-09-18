import pygame
import random
import sys
import serial
import time
import threading

# ---------- CONFIGURACIÓN ----------
WIDTH, HEIGHT = 640, 640 
FPS = 60
PLAYER_Y = HEIGHT - 50
PLAYER_SPEED = 6
BULLET_SPEED = -10
MAX_BULLETS = 4
SEGMENT_SIZE = 25
MUSHROOM_COUNT = 40
INITIAL_CENTIPEDE_LEN = 12
CENTIPEDE_SPEED_INCREMENT = 0.2
COLLISION_RANGE = 30  # rango aumentado de daño
HIT_FLASH_TIME = 5    # cuadros de parpadeo al recibir daño
# Puerto serial de Arduino
ARDUINO_PORT = 'COM8'  # Cambia según tu Arduino (tu mencionaste pin 2 para el botón, esto es el puerto COM)
BAUD_RATE = 9600
# -----------------------------------

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Sentipis - V5 (corregido)")
clock = pygame.time.Clock()
font = pygame.font.SysFont("consolas", 20)

# ---------- CARGAR IMÁGENES ----------
# Asegúrate de que las rutas existan; si no, reemplaza por rutas válidas o images por rectángulos temporales.
def load_img(path, fallback_size=None):
    try:
        img = pygame.image.load(path)
        return img
    except Exception as e:
        print(f"No se pudo cargar {path}: {e}")
        if fallback_size:
            surf = pygame.Surface(fallback_size, pygame.SRCALPHA)
            surf.fill((100,100,100,255))
            return surf
        else:
            return pygame.Surface((32,32), pygame.SRCALPHA)

background_img = pygame.image.load("C:/Users/Saenz/Pictures/ChatGPT Image Sep 15, 2025, 06_09_36 PM.png").convert()
player_img = pygame.image.load("C:/Users/Saenz/Pictures/003b00113651179.602c33d010a11.png").convert_alpha()
bullet_img = pygame.image.load("C:/Users/Saenz/Pictures/BALA.png").convert_alpha()
centipede_head_img = pygame.image.load("C:/Users/Saenz/Pictures/CABEZA.png").convert_alpha()
centipede_body_img = pygame.image.load("C:/Users/Saenz/Pictures/CUERPO.png").convert_alpha()
mushroom_img = pygame.image.load("C:/Users/Saenz/Pictures/HONGO.png").convert_alpha()

# Escalar imágenes (seguro aunque fallback también puede tener tamaño)
background_img = pygame.transform.scale(background_img, (640, 640))
player_img = pygame.transform.scale(player_img, (85, 80))
bullet_img = pygame.transform.scale(bullet_img, (30, 20))
centipede_head_img = pygame.transform.scale(centipede_head_img, (SEGMENT_SIZE, SEGMENT_SIZE))
centipede_body_img = pygame.transform.scale(centipede_body_img, (SEGMENT_SIZE, SEGMENT_SIZE))
mushroom_img = pygame.transform.scale(mushroom_img, (30, 30))

# ---------- SERIAL (Arduino en hilo) ----------
arduino = None
joystick_dx = 0.0
fire_button = 1  # 1 = no presionado (asumiendo pull-up), 0 = presionado
JOYSTICK_DEADZONE = 0.06  # evita drift pequeño

def safe_int(s, default=0):
    try:
        return int(s)
    except:
        return default

def arduino_reader():
    global joystick_dx, fire_button, arduino
    while True:
        try:
            if arduino and arduino.in_waiting > 0:
                line = arduino.readline().decode('utf-8', errors='ignore').strip()
                if not line:
                    continue
                # Soporta: "x,y,btn" o "x,btn" (si tu Arduino manda sólo x y btn)
                parts = [p.strip() for p in line.split(',') if p.strip()!='']
                if len(parts) >= 2:
                    if len(parts) == 3:
                        xStr, yStr, btnStr = parts[0], parts[1], parts[2]
                    else:
                        xStr, btnStr = parts[0], parts[1]
                        yStr = '512'
                    x = safe_int(xStr, 512)
                    btn = safe_int(btnStr, 1)
                    # normalizar x (suponiendo lectura 0..1023)
                    joystick_dx = (x - 512) / 512.0
                    # aplicar deadzone
                    if abs(joystick_dx) < JOYSTICK_DEADZONE:
                        joystick_dx = 0.0
                    fire_button = btn
        except Exception:
            # ignoramos errores para que el hilo no muera
            time.sleep(0.005)

try:
    arduino = serial.Serial(ARDUINO_PORT, BAUD_RATE, timeout=0.01)
    time.sleep(2)  # esperar conexión
    print("Arduino conectado en", ARDUINO_PORT)
    thread = threading.Thread(target=arduino_reader, daemon=True)
    thread.start()
except Exception as e:
    print("No se pudo conectar Arduino, usando teclado. Error:", e)
    arduino = None

# ----- ENTIDADES -----
class Player:
    def __init__(self):
        self.x = WIDTH // 2
        self.y = PLAYER_Y
        self.width = player_img.get_width()
        self.height = player_img.get_height()
        self.lives = 3
        self.hit_flash = 0

    def update(self, dx):
        self.x += dx
        self.x = max(self.width // 2, min(WIDTH - self.width // 2, self.x))
        if self.hit_flash > 0:
            self.hit_flash -= 1

    def draw(self, surf):
        rect = player_img.get_rect(center=(self.x, self.y))
        if self.hit_flash > 0:
            flash_img = player_img.copy()
            flash_img.fill((255,0,0,100), special_flags=pygame.BLEND_RGBA_MULT)
            surf.blit(flash_img, rect)
        else:
            surf.blit(player_img, rect)

class Bullet:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.active = True

    def update(self):
        self.y += BULLET_SPEED
        if self.y < -10:
            self.active = False

    def draw(self, surf):
        rect = bullet_img.get_rect(center=(self.x, self.y))
        surf.blit(bullet_img, rect)

class Mushroom:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.hp = random.choice([1,1,2])

    def hit(self):
        self.hp -= 1

    def is_dead(self):
        return self.hp <= 0

    def draw(self, surf):
        rect = mushroom_img.get_rect(center=(self.x, self.y))
        surf.blit(mushroom_img, rect)

class Segment:
    def __init__(self, x, y, dir=1, is_head=False):
        self.x = x
        self.y = y
        self.dir = dir
        self.size = SEGMENT_SIZE
        self.is_head = is_head

    def draw(self, surf):
        img = centipede_body_img if not self.is_head else centipede_head_img
        if self.is_head:
            angle = 0 if self.dir > 0 else 180
            rotated_img = pygame.transform.rotate(img, angle)
            rect = rotated_img.get_rect(center=(self.x, self.y))
            surf.blit(rotated_img, rect)
        else:
            rect = img.get_rect(center=(self.x, self.y))
            surf.blit(img, rect)

class Centipede:
    def __init__(self, length, speed=1.1):
        self.segments = []
        start_x = WIDTH // 2
        start_y = 40
        for i in range(length):
            seg = Segment(start_x - i*(SEGMENT_SIZE+2), start_y, dir=1, is_head=(i==0))
            self.segments.append(seg)
        self.speed = speed
        self.move_counter = 0
        self.move_threshold = 6

    def update(self, mushrooms):
        self.move_counter += self.speed
        if self.move_counter < self.move_threshold:
            return
        self.move_counter = 0
        if not self.segments:
            return
        head = self.segments[0]
        will_turn = False
        # Si choca con los bordes
        if head.x + head.dir*(SEGMENT_SIZE+2) < 0 or head.x + head.dir*(SEGMENT_SIZE+2) > WIDTH:
            will_turn = True
        else:
            # Si hay un hongo justo en el siguiente paso
            for m in mushrooms:
                next_x = head.x + head.dir*(SEGMENT_SIZE+2)
                if abs(m.x - next_x) < SEGMENT_SIZE and abs(m.y - head.y) < SEGMENT_SIZE:
                    will_turn = True
                    break
        if will_turn:
            for seg in self.segments:
                seg.y += SEGMENT_SIZE
                seg.dir *= -1
        else:
            prev_positions = [(seg.x, seg.y, seg.dir) for seg in self.segments]
            head.x += head.dir*(SEGMENT_SIZE+2)
            # Propagar posiciones hacia atrás
            for i in range(1, len(self.segments)):
                px, py, pdir = prev_positions[i-1]
                self.segments[i].x = px
                self.segments[i].y = py
                self.segments[i].dir = pdir

    def draw(self, surf):
        # Dibujar cuerpo luego cabeza (o en el orden que prefieras)
        for seg in self.segments[1:]:
            seg.draw(surf)
        if self.segments:
            self.segments[0].draw(surf)

    def hit_by_bullet(self, bx, by):
        for i, seg in enumerate(self.segments):
            # rango de colisión un poco más permisivo
            if abs(seg.x - bx) < SEGMENT_SIZE and abs(seg.y - by) < SEGMENT_SIZE:
                return i
        return None

    def remove_segment(self, index):
        if 0 <= index < len(self.segments):
            del self.segments[index]
            if self.segments:
                # asegurarse que la primera sea cabeza
                self.segments[0].is_head = True

# ----- INICIALIZACIÓN -----
player = Player()
bullets = []
mushrooms = [Mushroom(random.randint(20, WIDTH-20), random.randint(80, HEIGHT-160)) for _ in range(MUSHROOM_COUNT)]
centipede_speed = 1.1
centipede = Centipede(INITIAL_CENTIPEDE_LEN, speed=centipede_speed)
score = 0
level = 1

def shoot():
    active_count = len([b for b in bullets if b.active])
    if active_count < MAX_BULLETS:
        bullets.append(Bullet(player.x, player.y - 14))

def draw_text(surf, txt, x, y):
    txt_surf = font.render(txt, True, (255,255,255))
    surf.blit(txt_surf, (x,y))

# ----- BUCLE PRINCIPAL -----
running = True
fire_pressed = False

while running:
    dt = clock.tick(FPS)
    dx = 0
    fire = False

    # --- EVENTOS (IMPORTANTE!) ---
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # Lectura joystick desde hilo (si está conectado)
    if joystick_dx != 0.0:
        dx = joystick_dx * PLAYER_SPEED * 1.8
    if fire_button == 0:
        fire = True

    # Teclado si no hay joystick o además del joystick
    keys = pygame.key.get_pressed()
    if dx == 0:
        if keys[pygame.K_LEFT]:
            dx = -PLAYER_SPEED
        elif keys[pygame.K_RIGHT]:
            dx = PLAYER_SPEED
    if not fire:
        fire = keys[pygame.K_SPACE]

    # Control de disparo (evitar disparo continuo manteniendo botón)
    if fire and not fire_pressed:
        shoot()
        fire_pressed = True
    if not fire:
        fire_pressed = False

    # Actualización
    player.update(dx)
    for b in bullets:
        b.update()
    bullets = [b for b in bullets if b.active]
    centipede.update(mushrooms)

    # Colisiones balas-centipede
    for b in bullets:
        if not b.active:
            continue
        hit_index = centipede.hit_by_bullet(b.x, b.y)
        if hit_index is not None:
            seg = centipede.segments[hit_index]
            mushrooms.append(Mushroom(seg.x, seg.y))
            centipede.remove_segment(hit_index)
            b.active = False
            score += 100
            break

    # Colisiones balas-hongos
    for b in bullets:
        if not b.active:
            continue
        for m in mushrooms:
            if abs(b.x - m.x) < SEGMENT_SIZE and abs(b.y - m.y) < SEGMENT_SIZE:
                m.hit()
                b.active = False
                if m.is_dead():
                    try:
                        mushrooms.remove(m)
                    except ValueError:
                        pass
                    score += 5
                break

    # Colisiones centipede-jugador
    for seg in centipede.segments:
        if abs(seg.x - player.x) < COLLISION_RANGE and abs(seg.y - player.y) < COLLISION_RANGE:
            player.lives -= 1
            player.hit_flash = HIT_FLASH_TIME
            player.x = WIDTH//2
            player.y = PLAYER_Y
            if player.lives <= 0:
                running = False
            break

    # Nueva ronda / Nivel
    if len(centipede.segments) == 0:
        score += 500
        level += 1
        centipede_speed += CENTIPEDE_SPEED_INCREMENT
        centipede = Centipede(INITIAL_CENTIPEDE_LEN + level, speed=centipede_speed)
        for _ in range(8):
            mushrooms.append(Mushroom(random.randint(20, WIDTH-20), random.randint(80, HEIGHT-160)))

    # DIBUJO
    screen.blit(background_img, (0,0))
    for m in mushrooms:
        m.draw(screen)
    for b in bullets:
        b.draw(screen)
    centipede.draw(screen)
    player.draw(screen)
    draw_text(screen, f"Puntos: {score}", 8, 8)
    draw_text(screen, f"Vidas: {player.lives}", WIDTH-110, 8)
    draw_text(screen, f"Nivel: {level}", WIDTH//2-40, 8)
    draw_text(screen, "Controles: Arduino Joystick o ← →, SPACE", 8, HEIGHT-28)
    pygame.display.flip()

# FIN DEL JUEGO
screen.fill((0,0,0))
txt = font.render("GAME OVER", True, (255,0,0))
screen.blit(txt, (WIDTH//2 - txt.get_width()//2, HEIGHT//2 - 20))
txt2 = font.render(f"Puntos finales: {score}", True, (255,255,255))
screen.blit(txt2, (WIDTH//2 - txt2.get_width()//2, HEIGHT//2 + 10))
pygame.display.flip()
pygame.time.wait(500)
pygame.quit()
sys.exit()
