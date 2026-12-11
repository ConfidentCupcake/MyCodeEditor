"""Short-lived decorations in the Arcade scene: shots and particle bursts."""
import math
import random
from dataclasses import dataclass

from PyQt5.QtCore import QLineF, QPointF, Qt
from PyQt5.QtGui import QBrush, QColor, QPen
from PyQt5.QtWidgets import QGraphicsItem, QGraphicsScene

GRAVITY = 400.0   # scene units per second², pulls particles down


@dataclass
class Particle:
    item: QGraphicsItem
    vx: float
    vy: float
    life: float      # seconds left
    total: float     # seconds at the start, for the fade
    gravity: bool


class Effects:
    def __init__(self, scene: QGraphicsScene, rng: random.Random | None = None):
        self.scene = scene
        self.rng = rng or random.Random()
        self.particles: list[Particle] = []

    def shot(self, start: QPointF, end: QPointF, colour: str) -> None:
        line = self.scene.addLine(QLineF(start, end), QPen(QColor(colour), 3))
        self.particles.append(Particle(line, 0.0, 0.0, 0.15, 0.15, gravity=False))

    def burst(self, centre: QPointF, colour: str, count: int = 24) -> None:
        for _ in range(count):
            angle = self.rng.uniform(0, 2 * math.pi)
            speed = self.rng.uniform(80, 260)
            dot = self.scene.addEllipse(-3, -3, 6, 6, QPen(Qt.NoPen), QBrush(QColor(colour)))
            dot.setPos(centre)
            life = self.rng.uniform(0.4, 0.8)
            self.particles.append(Particle(dot, math.cos(angle) * speed, math.sin(angle) * speed,
                                           life, life, gravity=True))

    def update(self, dt: float) -> None:
        for particle in list(self.particles):
            particle.life -= dt
            if particle.life <= 0:
                self.scene.removeItem(particle.item)
                self.particles.remove(particle)
                continue
            if particle.gravity:
                particle.vy += GRAVITY * dt
            particle.item.moveBy(particle.vx * dt, particle.vy * dt)
            particle.item.setOpacity(particle.life / particle.total)