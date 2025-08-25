import pygame
import random
from circleshape import CircleShape
from constants import SHOT_RADIUS
from constants import ASTEROID_MIN_RADIUS


class Asteroid(CircleShape):
    def __init__(self, x, y, radius):
        super().__init__(x,y, radius)
    def draw(self, screen):
        pygame.draw.circle(screen, (255,255,255), self.position, self.radius, width = 2)
    def update(self, dt):
        self.position += self.velocity * dt
    def split(self):
        self.kill()
        if self.radius <= ASTEROID_MIN_RADIUS:
            return
        angle = random.uniform(20,50)
        first_baby = pygame.math.Vector2.rotate(self.velocity, angle)
        second_baby = pygame.math.Vector2.rotate(self.velocity, -angle)
        old_radius = self.radius
        new_radius = old_radius - ASTEROID_MIN_RADIUS
        first_baby_asteroid = Asteroid(self.position.x, self.position.y, new_radius)
        first_baby_asteroid.velocity = first_baby * 1.2
        second_baby_asteroid = Asteroid(self.position.x, self.position.y, new_radius)
        second_baby_asteroid.velocity = second_baby * 1.2