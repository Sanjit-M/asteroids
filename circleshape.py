import pygame
from constants import SCREEN_HEIGHT, SCREEN_WIDTH


class CircleShape(pygame.sprite.Sprite):
    """Base entity with 2D position, velocity, circular bounds, and screen wrap."""

    def __init__(self, x: float, y: float, radius: float):
        if hasattr(self, "containers"):
            super().__init__(self.containers)
        else:
            super().__init__()

        self.position = pygame.Vector2(x, y)
        self.velocity = pygame.Vector2(0, 0)
        self.radius = radius

    def draw(self, screen: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        pass

    def update(self, dt: float) -> None:
        pass

    def collision_check(self, other: "CircleShape") -> bool:
        actual_distance = self.position.distance_to(other.position)
        return actual_distance <= (self.radius + other.radius)

    def wrap_position(self, margin: float | None = None) -> None:
        pad = self.radius if margin is None else margin
        if self.position.x < -pad:
            self.position.x = SCREEN_WIDTH + pad
        elif self.position.x > SCREEN_WIDTH + pad:
            self.position.x = -pad

        if self.position.y < -pad:
            self.position.y = SCREEN_HEIGHT + pad
        elif self.position.y > SCREEN_HEIGHT + pad:
            self.position.y = -pad

    def is_offscreen(self, margin: float = 80.0) -> bool:
        return (
            self.position.x < -margin
            or self.position.x > SCREEN_WIDTH + margin
            or self.position.y < -margin
            or self.position.y > SCREEN_HEIGHT + margin
        )
