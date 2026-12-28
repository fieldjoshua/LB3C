"""
Procedural animations and automation patterns for LED displays
"""

import numpy as np
import math
import colorsys
import random
from typing import List, Tuple, Dict, Any
from functools import lru_cache
from .frames import ProceduralAnimation


class ColorWave(ProceduralAnimation):
    """Smooth color wave animation - optimized version"""
    
    def __init__(self, width: int, height: int, fps: float = 30, 
                 wave_speed: float = 1.0, color_speed: float = 0.5):
        super().__init__(width, height, fps)
        self.wave_speed = wave_speed
        self.color_speed = color_speed
        # Pre-calculate constants
        self.x_positions = np.linspace(0, 2 * np.pi, width)
        self.x_normalized = np.linspace(0, 1, width)
        
    def generate_frame(self, time: float) -> np.ndarray:
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        
        # Vectorized wave calculation
        wave = np.sin(self.x_positions + time * self.wave_speed)
        wave = (wave + 1) * 0.5  # Normalize to 0-1
        
        # Vectorized hue calculation
        hues = (time * self.color_speed + self.x_normalized) % 1.0
        
        # Convert HSV to RGB for each column
        for x in range(self.width):
            r, g, b = colorsys.hsv_to_rgb(hues[x], 1.0, wave[x])
            color = np.array([int(r * 255), int(g * 255), int(b * 255)], dtype=np.uint8)
            frame[:, x] = color
                
        return frame


class RainbowCycle(ProceduralAnimation):
    """Classic rainbow cycle animation - optimized version"""
    
    def __init__(self, width: int, height: int, fps: float = 30, 
                 cycle_speed: float = 0.2, diagonal: bool = False):
        super().__init__(width, height, fps)
        self.cycle_speed = cycle_speed
        self.diagonal = diagonal
        # Pre-calculate position arrays
        if diagonal:
            x_grid, y_grid = np.meshgrid(range(width), range(height))
            self.positions = (x_grid + y_grid) / (width + height)
        else:
            self.positions = np.linspace(0, 1, width)
        
    def generate_frame(self, time: float) -> np.ndarray:
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        
        # Calculate all hues at once
        time_offset = time * self.cycle_speed
        
        if self.diagonal:
            hues = (self.positions + time_offset) % 1.0
            # Convert HSV to RGB for each pixel
            for y in range(self.height):
                for x in range(self.width):
                    r, g, b = colorsys.hsv_to_rgb(hues[y, x], 1.0, 1.0)
                    frame[y, x] = [int(r * 255), int(g * 255), int(b * 255)]
        else:
            hues = (self.positions + time_offset) % 1.0
            # Convert HSV to RGB for each column
            for x in range(self.width):
                r, g, b = colorsys.hsv_to_rgb(hues[x], 1.0, 1.0)
                color = np.array([int(r * 255), int(g * 255), int(b * 255)], dtype=np.uint8)
                frame[:, x] = color
                
        return frame


class Plasma(ProceduralAnimation):
    """Plasma effect using sine wave interference - optimized version"""
    
    def __init__(self, width: int, height: int, fps: float = 30,
                 scale: float = 0.1, speed: float = 1.0):
        super().__init__(width, height, fps)
        self.scale = scale
        self.speed = speed
        # Pre-calculate coordinate grids
        x_coords = np.arange(width) * scale
        y_coords = np.arange(height) * scale
        self.cx, self.cy = np.meshgrid(x_coords, y_coords)
        
    def generate_frame(self, time: float) -> np.ndarray:
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        t = time * self.speed
        
        # Vectorized plasma calculation
        v1 = np.sin(self.cx + t)
        
        sin_t2 = math.sin(t/2)
        cos_t3 = math.cos(t/3)
        v2 = np.sin(10 * (self.cx * sin_t2 + self.cy * cos_t3) + t)
        
        cx_offset = self.cx + self.scale * math.sin(t/5)
        cy_offset = self.cy + self.scale * cos_t3
        v3 = np.sin(np.sqrt(100 * (cx_offset**2 + cy_offset**2) + 1) + t)
        
        # Combine and normalize
        v = (v1 + v2 + v3) / 3.0
        hues = (v + 1) * 0.5
        
        # Convert to RGB - still need per-pixel for HSV conversion
        for y in range(self.height):
            for x in range(self.width):
                r, g, b = colorsys.hsv_to_rgb(hues[y, x], 1.0, 1.0)
                frame[y, x] = [int(r * 255), int(g * 255), int(b * 255)]
                
        return frame


class Fire(ProceduralAnimation):
    """Animated fire effect - optimized version"""
    
    def __init__(self, width: int, height: int, fps: float = 30,
                 cooling: float = 55, sparking: float = 120):
        super().__init__(width, height, fps)
        self.cooling = cooling
        self.sparking = sparking
        self.heat = np.zeros((height + 2, width), dtype=float)  # Extra rows for boundary
        
    def generate_frame(self, time: float) -> np.ndarray:
        # Cool down every cell a little (vectorized)
        cooling_map = np.random.uniform(0, self.cooling/255, (self.height, self.width))
        self.heat[:self.height] = np.maximum(self.heat[:self.height] - cooling_map, 0)
        
        # Heat diffusion (vectorized where possible)
        for y in range(self.height - 1, 1, -1):
            self.heat[y] = (self.heat[y-1] + 2 * self.heat[y-2]) / 3.0
            
        # Randomly ignite new sparks at bottom
        spark_prob = self.sparking / 255.0
        spark_mask = np.random.random(self.width) < spark_prob
        self.heat[0, spark_mask] = np.random.uniform(0.7, 1.0, np.sum(spark_mask))
        
        # Convert heat to colors (vectorized)
        heat_clamped = np.clip(self.heat[:self.height], 0, 1)
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        
        # Black to red (heat < 0.33)
        mask1 = heat_clamped < 0.33
        frame[mask1, 0] = (heat_clamped[mask1] * 3 * 255).astype(np.uint8)
        
        # Red to yellow (0.33 <= heat < 0.66)
        mask2 = (heat_clamped >= 0.33) & (heat_clamped < 0.66)
        frame[mask2, 0] = 255
        frame[mask2, 1] = ((heat_clamped[mask2] - 0.33) * 3 * 255).astype(np.uint8)
        
        # Yellow to white (heat >= 0.66)
        mask3 = heat_clamped >= 0.66
        frame[mask3, 0] = 255
        frame[mask3, 1] = 255
        frame[mask3, 2] = np.minimum(255, ((heat_clamped[mask3] - 0.66) * 3 * 255).astype(np.uint8))
        
        # Flip vertically
        return frame[::-1]
        
        return frame


class Matrix(ProceduralAnimation):
    """Matrix-style falling text effect - optimized version"""
    
    def __init__(self, width: int, height: int, fps: float = 30,
                 drop_speed: float = 5.0, trail_length: int = 10):
        super().__init__(width, height, fps)
        self.drop_speed = drop_speed
        self.trail_length = trail_length
        self.drops = np.random.uniform(0, height, width)
        self.speeds = np.random.uniform(0.5, 1.5, width)
        # Pre-calculate brightness falloff
        self.brightness_falloff = np.linspace(1.0, 0.0, trail_length) ** 2
        
    def generate_frame(self, time: float) -> np.ndarray:
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        
        # Update drop positions (vectorized)
        self.drops += self.speeds * self.drop_speed * self.frame_duration
        
        # Reset drops that go off screen (vectorized)
        reset_mask = self.drops > self.height + self.trail_length
        num_reset = np.sum(reset_mask)
        if num_reset > 0:
            self.drops[reset_mask] = np.random.uniform(-self.trail_length, 0, num_reset)
            self.speeds[reset_mask] = np.random.uniform(0.5, 1.5, num_reset)
        
        # Draw drops (partially vectorized)
        for x in range(self.width):
            drop_y = int(self.drops[x])
            
            # Calculate valid y positions for the trail
            y_positions = drop_y - np.arange(self.trail_length)
            valid = (y_positions >= 0) & (y_positions < self.height)
            
            if np.any(valid):
                valid_y = y_positions[valid]
                valid_brightness = self.brightness_falloff[valid]
                
                # Set colors for valid positions
                frame[valid_y, x, 1] = (valid_brightness * 255).astype(np.uint8)  # Green
                frame[valid_y, x, 0] = (valid_brightness * 50).astype(np.uint8)   # Red
                frame[valid_y, x, 2] = (valid_brightness * 20).astype(np.uint8)   # Blue
                    
        return frame


class Sparkle(ProceduralAnimation):
    """Random sparkling/twinkling effect"""
    
    def __init__(self, width: int, height: int, fps: float = 30,
                 density: float = 0.02, fade_speed: float = 2.0,
                 color_mode: str = "white"):
        super().__init__(width, height, fps)
        self.density = density
        self.fade_speed = fade_speed
        self.color_mode = color_mode
        self.sparkles = {}  # Dict of (x,y): (brightness, hue)
        
    def generate_frame(self, time: float) -> np.ndarray:
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        
        # Add new sparkles
        num_new = int(self.width * self.height * self.density * self.frame_duration)
        for _ in range(num_new):
            x = random.randint(0, self.width - 1)
            y = random.randint(0, self.height - 1)
            if (x, y) not in self.sparkles:
                if self.color_mode == "rainbow":
                    hue = random.random()
                else:
                    hue = 0
                self.sparkles[(x, y)] = (1.0, hue)
                
        # Update and draw existing sparkles
        to_remove = []
        for (x, y), (brightness, hue) in self.sparkles.items():
            # Fade out
            brightness -= self.fade_speed * self.frame_duration
            
            if brightness <= 0:
                to_remove.append((x, y))
            else:
                self.sparkles[(x, y)] = (brightness, hue)
                
                # Draw sparkle
                if self.color_mode == "rainbow":
                    r, g, b = colorsys.hsv_to_rgb(hue, 1.0, brightness)
                    frame[y, x] = [int(r * 255), int(g * 255), int(b * 255)]
                else:
                    val = int(brightness * 255)
                    frame[y, x] = [val, val, val]
                    
        # Remove faded sparkles
        for key in to_remove:
            del self.sparkles[key]
            
        return frame


class Strobe(ProceduralAnimation):
    """Strobe light effect with configurable patterns"""
    
    def __init__(self, width: int, height: int, fps: float = 30,
                 frequency: float = 10.0, duty_cycle: float = 0.5,
                 color: Tuple[int, int, int] = (255, 255, 255)):
        super().__init__(width, height, fps)
        self.frequency = frequency
        self.duty_cycle = duty_cycle
        self.color = np.array(color, dtype=np.uint8)
        
    def generate_frame(self, time: float) -> np.ndarray:
        # Calculate strobe state
        phase = (time * self.frequency) % 1.0
        
        if phase < self.duty_cycle:
            # Strobe on
            frame = np.full((self.height, self.width, 3), self.color, dtype=np.uint8)
        else:
            # Strobe off
            frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
            
        return frame


class Breathe(ProceduralAnimation):
    """Breathing/pulsing effect"""
    
    def __init__(self, width: int, height: int, fps: float = 30,
                 breathe_speed: float = 0.5, min_brightness: float = 0.1,
                 color: Tuple[float, float, float] = (1.0, 1.0, 1.0)):
        super().__init__(width, height, fps)
        self.breathe_speed = breathe_speed
        self.min_brightness = min_brightness
        self.color = np.array(color)
        
    def generate_frame(self, time: float) -> np.ndarray:
        # Sine wave breathing pattern
        brightness = math.sin(time * self.breathe_speed * 2 * math.pi) * 0.5 + 0.5
        brightness = self.min_brightness + brightness * (1.0 - self.min_brightness)
        
        # Apply brightness to color
        color = (self.color * brightness * 255).astype(np.uint8)
        frame = np.full((self.height, self.width, 3), color, dtype=np.uint8)
        
        return frame


class Checkerboard(ProceduralAnimation):
    """Animated checkerboard pattern"""
    
    def __init__(self, width: int, height: int, fps: float = 30,
                 square_size: int = 8, scroll_speed: float = 0.0,
                 color1: Tuple[int, int, int] = (255, 255, 255),
                 color2: Tuple[int, int, int] = (0, 0, 0)):
        super().__init__(width, height, fps)
        self.square_size = square_size
        self.scroll_speed = scroll_speed
        self.color1 = np.array(color1, dtype=np.uint8)
        self.color2 = np.array(color2, dtype=np.uint8)
        
    def generate_frame(self, time: float) -> np.ndarray:
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        
        # Calculate scroll offset
        offset = int(time * self.scroll_speed * self.square_size) % (self.square_size * 2)
        
        for y in range(self.height):
            for x in range(self.width):
                # Determine which square we're in
                square_x = (x + offset) // self.square_size
                square_y = (y + offset) // self.square_size
                
                # Checkerboard logic
                if (square_x + square_y) % 2 == 0:
                    frame[y, x] = self.color1
                else:
                    frame[y, x] = self.color2

        return frame


def _hsv_to_rgb_array(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Vectorized HSV->RGB. Inputs in [0,1], any shape. Returns uint8 (..., 3)."""
    h = (h % 1.0) * 6.0
    i = np.floor(h).astype(np.int32) % 6
    f = h - np.floor(h)
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    r = np.choose(i, [v, q, p, p, t, v])
    g = np.choose(i, [t, v, v, q, p, p])
    b = np.choose(i, [p, p, t, v, v, q])
    rgb = np.stack([r, g, b], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


class Metaballs(ProceduralAnimation):
    """Soft glowing blobs that orbit and merge. Smooth at low resolution."""

    def __init__(self, width: int, height: int, fps: float = 30,
                 num_balls: int = 3, speed: float = 0.7,
                 hue_speed: float = 0.04):
        super().__init__(width, height, fps)
        self.num_balls = max(1, int(num_balls))
        self.speed = speed
        self.hue_speed = hue_speed
        self.xx, self.yy = np.meshgrid(
            np.arange(width, dtype=np.float32),
            np.arange(height, dtype=np.float32),
        )
        # Each ball gets distinct phase + frequency so they don't sync up.
        self.phases = np.linspace(0, 2 * np.pi, self.num_balls, endpoint=False)
        self.freqs_x = 1.0 + 0.3 * np.arange(self.num_balls)
        self.freqs_y = 1.3 + 0.4 * np.arange(self.num_balls)
        self.radius = (width + height) / 6.0

    def generate_frame(self, time: float) -> np.ndarray:
        field = np.zeros((self.height, self.width), dtype=np.float32)
        for i in range(self.num_balls):
            cx = self.width * (0.5 + 0.4 * np.sin(time * self.speed * self.freqs_x[i] + self.phases[i]))
            cy = self.height * (0.5 + 0.4 * np.cos(time * self.speed * self.freqs_y[i] + self.phases[i]))
            d2 = (self.xx - cx) ** 2 + (self.yy - cy) ** 2
            field += (self.radius * self.radius) / (d2 + 0.5)
        v = np.tanh(field / float(self.num_balls))
        # Use the normalized `v` (already 0..1, tanh-clamped) instead of
        # raw `field` whose magnitude scales quadratically with the render
        # resolution. Otherwise supersampling cycles the hue many times
        # within a single LED's area = looks "zoomed in".
        h = (v * 0.4 + time * self.hue_speed) % 1.0
        s = np.clip(0.6 + 0.3 * v, 0.0, 1.0)
        return _hsv_to_rgb_array(h, s, v)


class PlasmaFlow(ProceduralAnimation):
    """Sum-of-sines plasma with brightness shading. Replaces the boxy Plasma."""

    def __init__(self, width: int, height: int, fps: float = 30,
                 speed: float = 0.6, hue_speed: float = 0.07):
        super().__init__(width, height, fps)
        self.speed = speed
        self.hue_speed = hue_speed
        x = np.linspace(0.0, 1.0, max(width, 2), dtype=np.float32)
        y = np.linspace(0.0, 1.0, max(height, 2), dtype=np.float32)
        self.xx, self.yy = np.meshgrid(x[:width], y[:height])

    def generate_frame(self, time: float) -> np.ndarray:
        t = time * self.speed
        cx = self.xx - 0.5
        cy = self.yy - 0.5
        v = (
            np.sin(self.xx * 6.0 + t)
            + np.sin(self.yy * 6.0 + t * 1.3)
            + np.sin((self.xx + self.yy) * 5.0 + t * 0.7)
            + np.sin(np.sqrt(cx * cx + cy * cy) * 14.0 - t * 1.1)
        ) * 0.25  # roughly in [-1, 1]
        h = (v * 0.5 + 0.5 + time * self.hue_speed) % 1.0
        s = np.full_like(v, 0.85)
        bright = 0.55 + 0.45 * v  # gives shading, not flat fully-bright
        bright = np.clip(bright, 0.05, 1.0)
        return _hsv_to_rgb_array(h, s, bright)


class Tunnel(ProceduralAnimation):
    """Hypnotic radial tunnel. Twisting bands move toward / away from center."""

    def __init__(self, width: int, height: int, fps: float = 30,
                 zoom_speed: float = 0.6, twist: float = 2.0,
                 hue_speed: float = 0.08):
        super().__init__(width, height, fps)
        self.zoom_speed = zoom_speed
        self.twist = twist
        self.hue_speed = hue_speed
        cx = (width - 1) / 2.0
        cy = (height - 1) / 2.0
        xx, yy = np.meshgrid(
            np.arange(width, dtype=np.float32) - cx,
            np.arange(height, dtype=np.float32) - cy,
        )
        max_r = max(np.hypot(cx, cy), 1.0)
        self.r = np.hypot(xx, yy) / max_r
        self.theta = np.arctan2(yy, xx) / (2.0 * np.pi)

    def generate_frame(self, time: float) -> np.ndarray:
        u = self.twist * self.theta + 1.0 / (self.r + 0.15) + time * self.zoom_speed
        h = (u * 0.15 + time * self.hue_speed) % 1.0
        bands = 0.5 + 0.5 * np.sin(u * 2.0 * np.pi)
        # Vignette: dim toward edges so the tunnel feels deeper.
        vignette = np.clip(1.0 - 0.6 * self.r * self.r, 0.0, 1.0)
        v = np.clip(bands * (0.4 + 0.6 * vignette), 0.0, 1.0)
        s = np.full_like(v, 0.9)
        return _hsv_to_rgb_array(h, s, v)


class Aurora(ProceduralAnimation):
    """Northern-lights ribbons drifting horizontally. Cool palette, soft."""

    def __init__(self, width: int, height: int, fps: float = 30,
                 drift_speed: float = 0.4, ribbon_count: int = 2,
                 hue_center: float = 0.42, hue_range: float = 0.18):
        super().__init__(width, height, fps)
        self.drift_speed = drift_speed
        self.ribbon_count = max(1, int(ribbon_count))
        self.hue_center = hue_center  # 0.42 = teal-green
        self.hue_range = hue_range
        x = np.arange(width, dtype=np.float32)
        y = np.arange(height, dtype=np.float32)
        self.xx, self.yy = np.meshgrid(x, y)
        self.y_norm = self.yy / max(height - 1, 1)
        # Normalized x so the ribbon wobble has the same number of waves
        # across the strip regardless of render resolution. Without this
        # supersampling would pack more wobbles per ribbon = looks "zoomed".
        self.x_norm = self.xx / max(width - 1, 1)

    def generate_frame(self, time: float) -> np.ndarray:
        t = time * self.drift_speed
        # Sum of slow sines per ribbon, each centered at a different Y.
        intensity = np.zeros((self.height, self.width), dtype=np.float32)
        hue_field = np.zeros_like(intensity)
        for i in range(self.ribbon_count):
            y_center = (i + 1) / (self.ribbon_count + 1)
            wob = (
                0.10 * np.sin(self.x_norm * 5.5 + t * (1.0 + 0.3 * i))
                + 0.06 * np.sin(self.x_norm * 2.7 + t * 0.7)
            )
            band = np.exp(-((self.y_norm - y_center - wob) ** 2) / 0.012)
            intensity += band
            hue_field += band * (i / max(1, self.ribbon_count - 1))
        v = np.clip(intensity, 0.0, 1.0)
        # Hue centered on aurora green, wandering slightly with the field.
        hue = (
            self.hue_center
            + (hue_field / max(self.ribbon_count, 1) - 0.5) * self.hue_range
            + 0.05 * np.sin(time * 0.2)
        ) % 1.0
        s = np.full_like(v, 0.75)
        return _hsv_to_rgb_array(hue, s, v)


class DarkMatter(ProceduralAnimation):
    """Sparse glowing particles drifting on a black field. Pairs with --fade."""

    def __init__(self, width: int, height: int, fps: float = 30,
                 num_particles: int = 5, speed: float = 0.4,
                 sigma_frac: float = 0.07, hue_drift: float = 0.02,
                 seed: int = 42):
        super().__init__(width, height, fps)
        self.num = max(1, int(num_particles))
        self.speed = speed
        # Scale sigma with grid so particles look the same size whether
        # the animation is rendered at 10x10 or supersampled at 40x40.
        self.sigma = max(0.6, float(sigma_frac) * min(width, height))
        self.hue_drift = hue_drift
        rng = np.random.default_rng(seed)
        self.centers_x = rng.uniform(0.2, 0.8, self.num) * width
        self.centers_y = rng.uniform(0.2, 0.8, self.num) * height
        self.radii = rng.uniform(0.15, 0.4, self.num) * min(width, height)
        self.angular_v = rng.uniform(-1.0, 1.0, self.num)
        # Some particles also drift their orbit center (longer cycles).
        self.drift_v = rng.uniform(-0.15, 0.15, (self.num, 2))
        self.phase0 = rng.uniform(0, 2 * np.pi, self.num)
        self.hues = rng.uniform(0, 1, self.num)
        self.xx, self.yy = np.meshgrid(
            np.arange(width, dtype=np.float32),
            np.arange(height, dtype=np.float32),
        )
        self._two_sigma_sq = 2.0 * self.sigma * self.sigma

    def generate_frame(self, time: float) -> np.ndarray:
        accum = np.zeros((self.height, self.width, 3), dtype=np.float32)
        h_ones = np.empty_like(self.xx)
        s_field = np.full_like(self.xx, 0.85)
        for i in range(self.num):
            angle = self.phase0[i] + time * self.speed * self.angular_v[i]
            cx = self.centers_x[i] + self.radii[i] * np.cos(angle)
            cy = self.centers_y[i] + self.radii[i] * np.sin(angle)
            cx += self.drift_v[i, 0] * time
            cy += self.drift_v[i, 1] * time
            # Wrap-around so particles don't escape the grid.
            cx = cx % self.width
            cy = cy % self.height
            d2 = (self.xx - cx) ** 2 + (self.yy - cy) ** 2
            amp = np.exp(-d2 / self._two_sigma_sq)
            hue = (self.hues[i] + time * self.hue_drift) % 1.0
            h_ones.fill(hue)
            rgb = _hsv_to_rgb_array(h_ones, s_field, amp).astype(np.float32)
            accum += rgb
        return np.clip(accum, 0.0, 255.0).astype(np.uint8)


class SupernovaSampler(ProceduralAnimation):
    """Six supernovas against black space. Each fades in, undulates for ~30s,
    double-flashes its core at peak, then crossfades into the next.

    Designed to be played at >=2x supersampling so shape detail (rings,
    spikes, spirals) is visible on a coarse grid.
    """

    # Six novas, distinct shape + color palette per slot. Hues are in [0,1]:
    #   0.00 red, 0.08 orange, 0.13 gold, 0.30 lime, 0.40 emerald,
    #   0.50 cyan, 0.55 ice blue, 0.70 indigo, 0.75 violet, 0.92 hot pink.
    # Three additive Gaussian layers per nova, all centered:
    #   core (tiny + intense), mid (medium + saturated), halo (large + shaped).
    # Halo radius is bounded so at least the corner LEDs of a 10x10 grid stay
    # genuinely black.
    NOVAS = [
        dict(name='crimson_shock',
             core_hue=0.02, core_sat=1.0,  core_sigma=0.045, core_amp=1.4,
             mid_hue=0.95,  mid_sat=1.0,   mid_sigma=0.10,  mid_amp=0.95,
             halo_hue=0.52, halo_sat=0.95, halo_sigma=0.20, halo_amp=0.55,
             shape='rings', shape_param=2.4,
             undulate_rate=0.21),
        dict(name='violet_thorn',
             core_hue=0.78, core_sat=1.0,  core_sigma=0.045, core_amp=1.4,
             mid_hue=0.85,  mid_sat=1.0,   mid_sigma=0.10,  mid_amp=0.90,
             halo_hue=0.30, halo_sat=1.0,  halo_sigma=0.22, halo_amp=0.50,
             shape='spikes', shape_param=6,
             undulate_rate=0.17),
        dict(name='gold_blossom',
             core_hue=0.13, core_sat=1.0,  core_sigma=0.045, core_amp=1.4,
             mid_hue=0.06,  mid_sat=1.0,   mid_sigma=0.10,  mid_amp=0.95,
             halo_hue=0.92, halo_sat=0.95, halo_sigma=0.22, halo_amp=0.55,
             shape='rings', shape_param=3.2,
             undulate_rate=0.27),
        dict(name='glacier_forge',
             core_hue=0.58, core_sat=1.0,  core_sigma=0.045, core_amp=1.4,
             mid_hue=0.50,  mid_sat=1.0,   mid_sigma=0.10,  mid_amp=0.90,
             halo_hue=0.08, halo_sat=1.0,  halo_sigma=0.20, halo_amp=0.55,
             shape='spiral', shape_param=1.5,
             undulate_rate=0.19),
        dict(name='toxic_rays',
             core_hue=0.40, core_sat=1.0,  core_sigma=0.045, core_amp=1.4,
             mid_hue=0.32,  mid_sat=1.0,   mid_sigma=0.10,  mid_amp=0.95,
             halo_hue=0.92, halo_sat=0.95, halo_sigma=0.22, halo_amp=0.50,
             shape='spikes', shape_param=4,
             undulate_rate=0.23),
        dict(name='white_dwarf',
             core_hue=0.65, core_sat=1.0,  core_sigma=0.045, core_amp=1.4,
             mid_hue=0.72,  mid_sat=1.0,   mid_sigma=0.10,  mid_amp=0.85,
             halo_hue=0.00, halo_sat=0.0,  halo_sigma=0.22, halo_amp=0.65,
             shape='spiral', shape_param=2.5,
             undulate_rate=0.15),
    ]

    def __init__(self, width: int, height: int, fps: float = 30,
                 hold_seconds: float = 30.0,
                 pan_in_seconds: float = 1.2,
                 pan_out_seconds: float = 1.6,
                 black_gap_seconds: float = 0.35,
                 flash_seconds: float = 0.45):
        super().__init__(width, height, fps)
        self.hold = float(hold_seconds)
        self.pan_in = float(pan_in_seconds)
        self.pan_out = float(pan_out_seconds)
        self.black_gap = float(black_gap_seconds)
        self.flash = float(flash_seconds)
        # Each nova: pan in (zoom + brighten) -> double flash at peak ->
        # long hold with subtle undulation -> pan out (shrink + dim) ->
        # brief pure-black beat before the next nova zooms in.
        self.slot = (
            self.pan_in + self.flash + self.hold + self.pan_out + self.black_gap
        )
        x = np.arange(width, dtype=np.float32)
        y = np.arange(height, dtype=np.float32)
        self.xx, self.yy = np.meshgrid(x, y)
        self._scale = float(min(width, height))

    @staticmethod
    def _hue_rgb(hue: float, sat: float) -> Tuple[float, float, float]:
        h = np.array([hue % 1.0])
        s = np.array([sat])
        v = np.array([1.0])
        rgb = _hsv_to_rgb_array(h, s, v)[0]
        return float(rgb[0]) / 255.0, float(rgb[1]) / 255.0, float(rgb[2]) / 255.0

    def _render_nova(self, nova: dict, t_global: float, t_in_slot: float,
                     alpha: float, scale: float = 1.0) -> np.ndarray:
        """Render one centered nova with three additive Gaussian layers.

        alpha     - global brightness multiplier (0..1) for fade-in / pan-out
        scale     - radial scale (1.0 normal, <1 shrunken for pan effect)
        t_in_slot - flash envelope position (negative = no flash this frame)
        """
        # Always centered.
        cx = (self.width - 1) / 2.0
        cy = (self.height - 1) / 2.0

        # Subtle breathing + sub-pixel center wobble.
        breath = 1.0 + 0.05 * np.sin(t_global * nova['undulate_rate'])
        wobble_x = 0.25 * np.sin(t_global * nova['undulate_rate'] * 0.7)
        wobble_y = 0.25 * np.cos(t_global * nova['undulate_rate'] * 0.55)
        dx = self.xx - cx - wobble_x
        dy = self.yy - cy - wobble_y
        r2 = dx * dx + dy * dy
        r = np.sqrt(r2)

        sf = float(scale) * breath
        core_sigma = max(0.35, nova['core_sigma'] * self._scale * sf)
        mid_sigma = max(0.7, nova['mid_sigma'] * self._scale * sf)
        halo_sigma = max(1.2, nova['halo_sigma'] * self._scale * sf)
        core_g = np.exp(-r2 / (2.0 * core_sigma * core_sigma))
        mid_g = np.exp(-r2 / (2.0 * mid_sigma * mid_sigma))
        halo_g = np.exp(-r2 / (2.0 * halo_sigma * halo_sigma))

        # Shape modulates the outer halo only; core and mid stay clean blobs.
        shape = nova['shape']
        if shape == 'rings':
            ringwave = 0.5 + 0.5 * np.sin(r * nova['shape_param'] - t_global * 0.6)
            halo_g = halo_g * (0.35 + 0.65 * ringwave)
        elif shape == 'spikes':
            theta = np.arctan2(dy, dx)
            n = int(nova['shape_param'])
            spike = 0.5 + 0.5 * np.cos(n * theta + t_global * 0.25)
            halo_g = halo_g * (0.30 + 0.70 * spike)
        elif shape == 'spiral':
            theta = np.arctan2(dy, dx)
            spiral = 0.5 + 0.5 * np.sin(theta * 2.0 + r * nova['shape_param'] - t_global * 0.4)
            halo_g = halo_g * (0.30 + 0.70 * spiral)

        # Hard radial cutoff: anything past 2.6 sigma of the halo (with a
        # 1-pixel feather) is forced black so the corners stay genuinely
        # dark even at small grids.
        max_r = halo_sigma * 2.6
        cutoff = np.clip((max_r + 1.0 - r) / 1.5, 0.0, 1.0)
        halo_g *= cutoff
        mid_g *= cutoff

        # Apply layer amplitudes.
        core_amp = core_g * float(nova['core_amp'])
        mid_amp = mid_g * float(nova['mid_amp'])
        halo_amp = halo_g * float(nova['halo_amp'])

        # Double flash: boost the core only.
        if 0.0 <= t_in_slot <= self.flash:
            f1 = np.exp(-((t_in_slot - self.flash * 0.20) / (self.flash * 0.06)) ** 2)
            f2 = np.exp(-((t_in_slot - self.flash * 0.55) / (self.flash * 0.06)) ** 2)
            core_amp = core_amp * (1.0 + 3.5 * (f1 + f2))

        cr, cg, cb = self._hue_rgb(nova['core_hue'], nova['core_sat'])
        mr, mg, mb = self._hue_rgb(nova['mid_hue'], nova['mid_sat'])
        hr, hg, hb = self._hue_rgb(nova['halo_hue'], nova['halo_sat'])

        frame = np.empty((self.height, self.width, 3), dtype=np.float32)
        frame[..., 0] = core_amp * cr + mid_amp * mr + halo_amp * hr
        frame[..., 1] = core_amp * cg + mid_amp * mg + halo_amp * hg
        frame[..., 2] = core_amp * cb + mid_amp * mb + halo_amp * hb
        frame *= 255.0 * float(alpha)
        return frame  # caller clips & casts

    @staticmethod
    def _smoothstep(u: float) -> float:
        u = max(0.0, min(1.0, u))
        return u * u * (3.0 - 2.0 * u)

    def generate_frame(self, time: float) -> np.ndarray:
        n_novas = len(self.NOVAS)
        idx = int(time // self.slot) % n_novas
        t_in = time % self.slot
        cur = self.NOVAS[idx]

        # Phase boundaries (cumulative).
        b1 = self.pan_in
        b2 = b1 + self.flash
        b3 = b2 + self.hold
        b4 = b3 + self.pan_out
        # b4..slot is the black gap.

        if t_in < b1:
            # Pan in: zoom from 30% scale to full while alpha 0 -> 1.
            u = self._smoothstep(t_in / self.pan_in)
            scale = 0.3 + 0.7 * u
            frame = self._render_nova(cur, time, -1.0, alpha=u, scale=scale)
        elif t_in < b2:
            # Double flash at full size.
            flash_t = t_in - b1
            frame = self._render_nova(cur, time, flash_t, alpha=1.0, scale=1.0)
        elif t_in < b3:
            # Long undulation hold.
            frame = self._render_nova(cur, time, -1.0, alpha=1.0, scale=1.0)
        elif t_in < b4:
            # Pan away: shrink from full to ~10% while alpha 1 -> 0.
            u = self._smoothstep((t_in - b3) / self.pan_out)
            scale = 1.0 - 0.9 * u
            frame = self._render_nova(cur, time, -1.0,
                                      alpha=1.0 - u, scale=max(scale, 0.05))
        else:
            # Pure-black beat between novas. One frame's worth of nothing.
            return np.zeros((self.height, self.width, 3), dtype=np.uint8)

        return np.clip(frame, 0.0, 255.0).astype(np.uint8)


class SupernovaBlend(ProceduralAnimation):
    """Six supernovas, each crossfading slowly into the next over ~30s.

    Differences vs. supernova_sampler:
      - Long overlapping crossfade (30s default), not a pan-away.
      - Core layer is a hard disc with anti-aliased edge (no blur).
      - Halo shape modulator can be sharpened per-nova so the outer
        rings/spikes/spirals have hard black gaps between bright bands.
    """

    # Concentric layers per nova:
    #   core      - hard disc at center (no blur, super-concentrated)
    #   [GAP]     - genuinely black ring between core and mid
    #   mid       - annular Gaussian ring at mid_peak (color #2)
    #   [GAP]     - genuinely black ring between mid and halo
    #   halo      - annular Gaussian ring at halo_peak, shape-modulated
    #   [black]   - corners stay black via radial cutoff
    # Layered design: hard sharp core + soft Gaussian mid + soft Gaussian halo.
    # Colors blend smoothly outward as a graduated radial gradient (NOT
    # discrete planet-like rings). Shape modulator on halo is intentionally
    # gentle so it suggests motion/structure without splitting into hard bands.
    # Hue: three discrete zones (core / mid / halo), hard 3-way split.
    # Brightness: each zone has its OWN annular Gaussian "bump" so the
    #   outer layers look soft and diffuse (blurred), not like flat color
    #   blocks. The hue itself stays exactly one of three per pixel.
    # Radii pulled back up a bit so the nova has more presence on the strip.
    NOVAS = [
        dict(name='crimson_shock',
             core_hue=0.02, mid_hue=0.95, halo_hue=0.52,
             core_radius=0.10, mid_at=0.20, mid_width=0.06,
             halo_at=0.34,    halo_width=0.08, sat=1.0,
             shape='rings', shape_param=3.0, modulation_depth=0.30,
             undulate_rate=0.21),
        dict(name='violet_thorn',
             core_hue=0.78, mid_hue=0.85, halo_hue=0.30,
             core_radius=0.10, mid_at=0.20, mid_width=0.06,
             halo_at=0.36,    halo_width=0.08, sat=1.0,
             shape='spikes', shape_param=6, modulation_depth=0.25,
             undulate_rate=0.17),
        dict(name='gold_blossom',
             core_hue=0.13, mid_hue=0.06, halo_hue=0.92,
             core_radius=0.10, mid_at=0.20, mid_width=0.06,
             halo_at=0.36,    halo_width=0.08, sat=1.0,
             shape='rings', shape_param=4.0, modulation_depth=0.30,
             undulate_rate=0.27),
        dict(name='glacier_forge',
             core_hue=0.58, mid_hue=0.50, halo_hue=0.08,
             core_radius=0.10, mid_at=0.20, mid_width=0.06,
             halo_at=0.34,    halo_width=0.08, sat=1.0,
             shape='spiral', shape_param=2.0, modulation_depth=0.25,
             undulate_rate=0.19),
        dict(name='toxic_rays',
             core_hue=0.40, mid_hue=0.32, halo_hue=0.92,
             core_radius=0.10, mid_at=0.20, mid_width=0.06,
             halo_at=0.36,    halo_width=0.08, sat=1.0,
             shape='spikes', shape_param=4, modulation_depth=0.30,
             undulate_rate=0.23),
        dict(name='white_dwarf',
             core_hue=0.65, mid_hue=0.72, halo_hue=0.00, halo_sat=0.0,
             core_radius=0.10, mid_at=0.20, mid_width=0.06,
             halo_at=0.36,    halo_width=0.08, sat=1.0,
             shape='spiral', shape_param=3.0, modulation_depth=0.25,
             undulate_rate=0.15),
    ]

    def __init__(self, width: int, height: int, fps: float = 30,
                 hold_seconds: float = 30.0,
                 crossfade_seconds: float = 30.0,
                 flash_seconds: float = 0.45,
                 dark_matter_count: int = 5,
                 dark_matter_seed: int = 17):
        super().__init__(width, height, fps)
        self.hold = float(hold_seconds)
        self.crossfade = float(crossfade_seconds)
        self.flash = float(flash_seconds)
        self.slot = self.crossfade + self.flash + self.hold
        x = np.arange(width, dtype=np.float32)
        y = np.arange(height, dtype=np.float32)
        self.xx, self.yy = np.meshgrid(x, y)
        self._scale = float(min(width, height))

        # Dark-matter "donuts": concentric Gaussian rings of darkness that
        # dim brightness at a given radius from the nova's center. Mix of
        # SKINNY (narrow sigma) and BLURRED (wider sigma) rings. Each ring
        # slowly drifts radially so the pattern isn't static.
        rng = np.random.default_rng(dark_matter_seed)
        n = max(0, int(dark_matter_count))
        self.n_dark = n
        # Ring radii spread across the lit zones, with enough spacing that
        # the rings don't overlap themselves into a wall of black. Sample
        # evenly with a small jitter rather than fully uniform.
        evenly = np.linspace(0.11, 0.40, n) if n > 0 else np.zeros(n)
        jitter = rng.uniform(-0.015, 0.015, n)
        self.dark_r0 = (evenly + jitter).astype(np.float32)
        # Mix of skinny and blurred rings. Skinny rings make fine dark
        # threads; blurred rings make broad soft shadows that feather out.
        skinny = rng.uniform(0.010, 0.025, n).astype(np.float32)
        blurred = rng.uniform(0.045, 0.080, n).astype(np.float32)
        is_skinny = (rng.random(n) < 0.5)
        self.dark_sigma_r = np.where(is_skinny, skinny, blurred)
        # All rings reach pure black at their darkest (radial center of the
        # ring). Gaussian falloff makes the dimming get lighter as you move
        # radially away from each ring's center.
        self.dark_strength = np.full(n, 1.0, dtype=np.float32)
        # Slow radial drift (rings expand/contract very slowly).
        self.dark_drift = rng.uniform(-0.012, 0.012, n).astype(np.float32)

    @staticmethod
    def _hue_rgb(hue: float, sat: float) -> Tuple[float, float, float]:
        h = np.array([hue % 1.0])
        s = np.array([sat])
        v = np.array([1.0])
        rgb = _hsv_to_rgb_array(h, s, v)[0]
        return float(rgb[0]) / 255.0, float(rgb[1]) / 255.0, float(rgb[2]) / 255.0

    @staticmethod
    def _smoothstep(u: float) -> float:
        u = max(0.0, min(1.0, u))
        return u * u * (3.0 - 2.0 * u)

    @staticmethod
    def _lerp_hue(h1: float, h2: float, t: np.ndarray) -> np.ndarray:
        """Lerp between two hues along the SHORT way around the wheel."""
        diff = (h2 - h1) % 1.0
        if diff > 0.5:
            diff -= 1.0
        return (h1 + diff * t) % 1.0

    def _render_nova(self, nova: dict, t_global: float, t_in_slot: float,
                     alpha: float) -> np.ndarray:
        """One-hue-per-pixel renderer.

        Each pixel's color is determined by lerping core_hue -> mid_hue ->
        halo_hue based on its radial position. Brightness is a separate
        radial envelope (hard core + soft halo) plus a soft modulation
        from the shape function. Because each pixel has exactly one hue,
        layers cannot wash each other out at the center.
        """
        cx = (self.width - 1) / 2.0
        cy = (self.height - 1) / 2.0

        breath = 1.0 + 0.05 * np.sin(t_global * nova['undulate_rate'])
        wobble_x = 0.25 * np.sin(t_global * nova['undulate_rate'] * 0.7)
        wobble_y = 0.25 * np.cos(t_global * nova['undulate_rate'] * 0.55)
        dx = self.xx - cx - wobble_x
        dy = self.yy - cy - wobble_y
        r = np.sqrt(dx * dx + dy * dy)

        # Radial bands (in 'pixels' at this resolution).
        scale = self._scale * breath
        core_r = max(0.5, nova['core_radius'] * scale)
        mid_r = nova['mid_at'] * scale
        mid_w = max(0.7, nova['mid_width'] * scale)
        halo_r = nova['halo_at'] * scale
        halo_w = max(1.0, nova['halo_width'] * scale)

        # HUE FIELD: hard 3-way split. Boundaries are at the midpoints
        # between the core/mid and mid/halo radii. Each pixel ends up
        # with EXACTLY ONE of {core_hue, mid_hue, halo_hue}.
        ch = float(nova['core_hue'])
        mh = float(nova['mid_hue'])
        hh = float(nova['halo_hue'])
        b_cm = (core_r + mid_r) / 2.0
        b_mh = (mid_r + halo_r) / 2.0
        hue_field = np.where(r < b_cm, ch,
                     np.where(r < b_mh, mh, hh)).astype(np.float32)

        # Saturation field: per-zone too. Halo_sat lets e.g. white_dwarf's
        # outer ring desaturate to white.
        sat_core = float(nova.get('sat', 1.0))
        sat_halo = float(nova.get('halo_sat', sat_core))
        sat_field = np.where(r < b_mh, sat_core, sat_halo).astype(np.float32)

        # BRIGHTNESS: each zone has its own brightness bump so the outer
        # layers look soft/blurry rather than flat color blocks. Hue stays
        # one of three; only brightness varies smoothly within a zone.
        # Core: hard disc, full 1.0 (no blur on the center).
        # Mid:  annular Gaussian peaking at mid_r, capped at 0.75.
        # Halo: annular Gaussian peaking at halo_r, capped at 0.55.
        core_disc = np.clip(core_r + 0.5 - r, 0.0, 1.0)
        mid_bump = 0.75 * np.exp(-((r - mid_r) ** 2) / (2.0 * mid_w * mid_w))
        halo_bump = 0.55 * np.exp(-((r - halo_r) ** 2) / (2.0 * halo_w * halo_w))
        value_field = np.maximum(np.maximum(core_disc, mid_bump), halo_bump)

        # Soft shape modulation on brightness only (not hue). Clamped so it
        # never cuts to black.
        depth = float(nova.get('modulation_depth', 0.30))
        shape = nova['shape']
        if shape == 'rings':
            raw = 0.5 + 0.5 * np.sin(r * nova['shape_param'] - t_global * 0.6)
        elif shape == 'spikes':
            theta = np.arctan2(dy, dx)
            n = int(nova['shape_param'])
            raw = 0.5 + 0.5 * np.cos(n * theta + t_global * 0.25)
        elif shape == 'spiral':
            theta = np.arctan2(dy, dx)
            raw = 0.5 + 0.5 * np.sin(theta * 2.0 + r * nova['shape_param']
                                     - t_global * 0.4)
        else:
            raw = np.ones_like(value_field)
        modulator = (1.0 - depth) + depth * raw  # [1-depth, 1]
        # Don't modulate inside the core - keep it crisp & full-bright.
        modulator = np.where(core_disc > 0.5, 1.0, modulator)
        value_field = value_field * modulator

        # Hard radial cutoff so corners stay black. Set just past the halo's
        # outer falloff so a generous black margin remains.
        max_r = halo_r + halo_w * 2.0
        cutoff = np.clip((max_r + 1.0 - r) / 1.5, 0.0, 1.0)
        value_field = value_field * cutoff

        # Concentric dark-matter donuts: each is an annular Gaussian
        # darkness at radius ring_r with radial width sigma_r. Skinny
        # rings read as fine dark threads; blurred rings as broad shadows.
        # Rings drift radially over time. Core is spared from dimming.
        if self.n_dark > 0:
            dark_field = np.zeros_like(value_field)
            for i in range(self.n_dark):
                ring_r = (float(self.dark_r0[i])
                          + t_global * float(self.dark_drift[i])) * scale
                sigma_r = max(0.5, float(self.dark_sigma_r[i]) * scale)
                spot = float(self.dark_strength[i]) * np.exp(
                    -((r - ring_r) ** 2) / (2.0 * sigma_r * sigma_r)
                )
                np.maximum(dark_field, spot, out=dark_field)
            dark_field = dark_field * (1.0 - core_disc)
            value_field = value_field * (1.0 - dark_field)

        # Double flash boosts the core's brightness (not hue).
        if 0.0 <= t_in_slot <= self.flash:
            f1 = np.exp(-((t_in_slot - self.flash * 0.20) / (self.flash * 0.06)) ** 2)
            f2 = np.exp(-((t_in_slot - self.flash * 0.55) / (self.flash * 0.06)) ** 2)
            value_field = value_field + core_disc * 2.5 * (f1 + f2)

        rgb = _hsv_to_rgb_array(
            hue_field.astype(np.float32),
            np.clip(sat_field, 0.0, 1.0).astype(np.float32),
            np.clip(value_field, 0.0, 1.0).astype(np.float32),
        )
        return rgb.astype(np.float32) * float(alpha)

    def generate_frame(self, time: float) -> np.ndarray:
        n = len(self.NOVAS)
        cycle_idx = int(time // self.slot)
        idx = cycle_idx % n
        t_in = time % self.slot
        cur = self.NOVAS[idx]

        if t_in < self.crossfade:
            # Long crossfade: this nova fades in on top of the previous
            # nova fading out. On the very first cycle there's no previous.
            u = self._smoothstep(t_in / self.crossfade)
            frame = self._render_nova(cur, time, -1.0, alpha=u)
            if cycle_idx > 0:
                prev = self.NOVAS[(idx - 1) % n]
                frame = frame + self._render_nova(prev, time, -1.0,
                                                  alpha=1.0 - u)
        elif t_in < self.crossfade + self.flash:
            # Now fully visible: double flash from the core.
            flash_t = t_in - self.crossfade
            frame = self._render_nova(cur, time, flash_t, alpha=1.0)
        else:
            # Long stable hold with subtle undulation.
            frame = self._render_nova(cur, time, -1.0, alpha=1.0)

        return np.clip(frame, 0.0, 255.0).astype(np.uint8)


class CosmicDrift(ProceduralAnimation):
    """Layered cosmic scene with parallax depth.

    Five composited layers, each moving at its own speed, scale, and
    color temperature so the eye reads depth (atmospheric perspective +
    motion parallax):

      1. Deep nebula     - sum-of-sines field, slow, cool palette, dim
      2. Mid dust        - drifting warm Gaussian blobs, moderate motion
      3. Far stars       - faint blue-white pinpoints, slow drift, slow twinkle
      4. Near stars      - bright pinpoints, faster drift, fast twinkle
      5. Pulse           - occasional bright shockwave from center

    Composited additively then clipped, so the bright foreground layers
    pop above the dim background layers without washing them out.
    """

    def __init__(self, width: int, height: int, fps: float = 30,
                 num_dust: int = 10,
                 num_far_stars: int = 14,
                 num_near_stars: int = 8,
                 pulse_period: float = 11.0,
                 seed: int = 42):
        super().__init__(width, height, fps)
        self._scale = float(min(width, height))
        x = np.arange(width, dtype=np.float32)
        y = np.arange(height, dtype=np.float32)
        self.xx, self.yy = np.meshgrid(x, y)

        rng = np.random.default_rng(seed)

        # ---- Nebula: 4 plane waves at random angles + low frequencies.
        # The result is a smooth low-contrast field that drifts slowly.
        n_neb = 4
        self.neb_freq = rng.uniform(0.04, 0.10, n_neb).astype(np.float32)
        self.neb_dir = rng.uniform(0, 2 * np.pi, n_neb).astype(np.float32)
        self.neb_speed = rng.uniform(0.05, 0.15, n_neb).astype(np.float32)
        # Blue->violet base; the field's value modulates hue locally so
        # the wisps also drift through indigo / purple / soft pink.
        self.neb_hue_base = float(rng.uniform(0.62, 0.76))

        # ---- Metaballs: orbital blobs that merge softly via inverse-square
        # field accumulation. Far more interesting than linear drift -
        # they smear together as their orbits cross. This is the mid-depth
        # layer between nebula and stars.
        self.num_balls = int(num_dust)
        speed_scale = self._scale / 80.0
        # Each ball orbits its own center with its own frequency / phase
        # so the field never settles into a periodic-looking pattern.
        self.ball_phase = np.linspace(0, 2 * np.pi, self.num_balls,
                                      endpoint=False).astype(np.float32)
        self.ball_freq_x = (1.0 + 0.3 * np.arange(self.num_balls)).astype(np.float32)
        self.ball_freq_y = (1.3 + 0.4 * np.arange(self.num_balls)).astype(np.float32)
        self.ball_speed = 0.5
        # Smaller balls than the standalone metaballs animation since they
        # share the strip with stars + nebula + pulses.
        self.ball_radius = self._scale / 5.5
        # Pink to violet to magenta hues, one per ball.
        self.ball_hue = rng.uniform(0.78, 0.98, self.num_balls).astype(np.float32) % 1.0
        # Slow hue drift so the colors evolve over time.
        self.ball_hue_drift = rng.uniform(0.005, 0.020, self.num_balls).astype(np.float32)

        # ---- Stars (two depth tiers).
        self.num_far = int(num_far_stars)
        self.num_near = int(num_near_stars)
        # Far stars: slow drift, dim, small, pale blue tint, slow twinkle.
        self.far_x0 = rng.uniform(0, width, self.num_far).astype(np.float32)
        self.far_y0 = rng.uniform(0, height, self.num_far).astype(np.float32)
        self.far_vx = rng.uniform(-0.15, 0.15, self.num_far).astype(np.float32) * speed_scale
        self.far_vy = rng.uniform(-0.15, 0.15, self.num_far).astype(np.float32) * speed_scale
        self.far_hue = rng.uniform(0.55, 0.70, self.num_far).astype(np.float32)
        self.far_sat = rng.uniform(0.10, 0.30, self.num_far).astype(np.float32)
        self.far_sigma = rng.uniform(0.012, 0.022, self.num_far).astype(np.float32) * self._scale
        self.far_amp = rng.uniform(0.30, 0.55, self.num_far).astype(np.float32)
        self.far_twink_phase = rng.uniform(0, 2 * np.pi, self.num_far).astype(np.float32)
        self.far_twink_rate = rng.uniform(0.4, 1.0, self.num_far).astype(np.float32)

        # Near stars: faster drift, brighter, larger, warmer/whiter, fast twinkle.
        self.near_x0 = rng.uniform(0, width, self.num_near).astype(np.float32)
        self.near_y0 = rng.uniform(0, height, self.num_near).astype(np.float32)
        self.near_vx = rng.uniform(-0.6, 0.6, self.num_near).astype(np.float32) * speed_scale
        self.near_vy = rng.uniform(-0.6, 0.6, self.num_near).astype(np.float32) * speed_scale
        # Mostly near-white with a slight pink/cyan tint - the saturation
        # is low so they read as bright stars more than colored points,
        # but the hue keeps them in-family with the nebula+dust palette.
        # Half tint pink, half tint cyan - more variety within the theme.
        tint_pink = rng.random(self.num_near) < 0.5
        self.near_hue = np.where(
            tint_pink,
            rng.uniform(0.88, 0.98, self.num_near),  # pink-magenta
            rng.uniform(0.50, 0.62, self.num_near),  # cyan-blue
        ).astype(np.float32)
        self.near_sat = rng.uniform(0.10, 0.30, self.num_near).astype(np.float32)
        self.near_sigma = rng.uniform(0.020, 0.035, self.num_near).astype(np.float32) * self._scale
        self.near_amp = rng.uniform(0.65, 1.00, self.num_near).astype(np.float32)
        self.near_twink_phase = rng.uniform(0, 2 * np.pi, self.num_near).astype(np.float32)
        self.near_twink_rate = rng.uniform(1.5, 3.5, self.num_near).astype(np.float32)

        # ---- Pulse (central shockwave that fires periodically).
        self.pulse_period = float(pulse_period)
        # Pulse alternates through pink/blue/violet/cyan/magenta so the
        # periodic shockwave reads in the same palette as the rest.
        self.pulse_hues = np.array(
            [0.92, 0.62, 0.85, 0.55, 0.78, 0.95], dtype=np.float32
        )

    # ---- Layer renderers --------------------------------------------------

    def _layer_nebula(self, t: float) -> np.ndarray:
        # Build a low-contrast value field from 4 moving plane waves.
        x = self.xx / self._scale
        y = self.yy / self._scale
        v = np.zeros_like(x)
        for i in range(len(self.neb_freq)):
            f = float(self.neb_freq[i]) * 2.0 * np.pi
            d = float(self.neb_dir[i])
            phase = t * float(self.neb_speed[i]) * 2.0 * np.pi
            v = v + np.sin(f * (x * np.cos(d) + y * np.sin(d)) + phase)
        v = v / len(self.neb_freq)  # roughly [-1, 1]
        v = 0.5 + 0.5 * v  # [0, 1]
        # Sparse wisps - most of strip stays black so foreground can pop.
        v = np.clip(v - 0.55, 0.0, 1.0)
        v = v * v
        # Hue drifts blue -> violet -> soft pink across the wisps so the
        # nebula doesn't read as a single flat blue. Bright wisps lean
        # toward the pinker side; dim toward deep blue.
        h = (self.neb_hue_base + 0.18 * v + 0.05 * np.sin(t * 0.05)) % 1.0
        s = np.full_like(v, 0.85, dtype=np.float32)
        v_field = (0.45 * v).astype(np.float32)
        return _hsv_to_rgb_array(h.astype(np.float32),
                                 s, v_field).astype(np.float32)

    def _layer_dust(self, t: float) -> np.ndarray:
        # Metaballs: each ball orbits and contributes 1/r^2 to a scalar field
        # that, when normalized, reads as merging soft blobs. We separately
        # accumulate per-ball-color RGB weighted by that ball's contribution
        # so the field's color blends smoothly where balls overlap.
        accum_field = np.zeros((self.height, self.width), dtype=np.float32)
        accum_rgb = np.zeros((self.height, self.width, 3), dtype=np.float32)
        h_ones = np.empty_like(self.xx)
        s_field = np.full_like(self.xx, 0.85, dtype=np.float32)
        r2_const = self.ball_radius * self.ball_radius
        for i in range(self.num_balls):
            cx = self.width * (
                0.5 + 0.4 * np.sin(t * self.ball_speed * float(self.ball_freq_x[i])
                                    + float(self.ball_phase[i]))
            )
            cy = self.height * (
                0.5 + 0.4 * np.cos(t * self.ball_speed * float(self.ball_freq_y[i])
                                    + float(self.ball_phase[i]))
            )
            d2 = (self.xx - cx) ** 2 + (self.yy - cy) ** 2
            contrib = r2_const / (d2 + 0.5)
            accum_field += contrib
            # Color contribution weighted by this ball's local field strength.
            hue = (float(self.ball_hue[i]) + t * float(self.ball_hue_drift[i])) % 1.0
            h_ones.fill(hue)
            v_field = (contrib / float(self.num_balls)).astype(np.float32)
            accum_rgb += _hsv_to_rgb_array(h_ones, s_field,
                                           np.clip(v_field, 0.0, 1.0)).astype(np.float32)
        # Smooth gating: tanh of the total field gives soft blob shapes.
        # Subtract a threshold first so the field is BLACK in the spaces
        # between balls instead of contributing a low-grade glow.
        gated = np.maximum(0.0, np.tanh(accum_field / float(self.num_balls)) - 0.20)
        # Renormalize and cap so metaballs don't overpower stars/pulse.
        return accum_rgb * (gated[..., None] * 0.40)

    def _layer_stars(self, t: float, near: bool) -> np.ndarray:
        accum = np.zeros((self.height, self.width, 3), dtype=np.float32)
        h_ones = np.empty_like(self.xx)
        s_ones = np.empty_like(self.xx)
        if near:
            n = self.num_near
            x0, y0 = self.near_x0, self.near_y0
            vx, vy = self.near_vx, self.near_vy
            hues, sats = self.near_hue, self.near_sat
            sigs, amps = self.near_sigma, self.near_amp
            tp, tr = self.near_twink_phase, self.near_twink_rate
        else:
            n = self.num_far
            x0, y0 = self.far_x0, self.far_y0
            vx, vy = self.far_vx, self.far_vy
            hues, sats = self.far_hue, self.far_sat
            sigs, amps = self.far_sigma, self.far_amp
            tp, tr = self.far_twink_phase, self.far_twink_rate

        for i in range(n):
            cx = (float(x0[i]) + float(vx[i]) * t) % self.width
            cy = (float(y0[i]) + float(vy[i]) * t) % self.height
            sig = max(0.5, float(sigs[i]))
            # Twinkle: brightness modulated by a sine; near stars twinkle harder.
            base = float(amps[i])
            twink = 0.5 + 0.5 * np.sin(t * float(tr[i]) + float(tp[i]))
            depth_amp = base * (0.35 + 0.65 * twink) if near else base * (0.55 + 0.45 * twink)
            d2 = (self.xx - cx) ** 2 + (self.yy - cy) ** 2
            amp = depth_amp * np.exp(-d2 / (2.0 * sig * sig))
            h_ones.fill(float(hues[i]))
            s_ones.fill(float(sats[i]))
            rgb = _hsv_to_rgb_array(h_ones, s_ones, amp).astype(np.float32)
            accum += rgb
        return accum

    def _layer_pulse(self, t: float) -> np.ndarray:
        # One pulse per pulse_period. Within each, a shockwave expands from
        # the center for ~1.5 seconds, brightening then fading.
        slot = self.pulse_period
        idx = int(t // slot)
        t_in = (t % slot)
        # Pulse only in the first 1.8s of each period (rest is quiet).
        burst_dur = 1.8
        if t_in > burst_dur:
            return np.zeros((self.height, self.width, 3), dtype=np.float32)
        u = t_in / burst_dur  # 0..1
        # Shockwave radius grows linearly; brightness fades as 1-u.
        cx = (self.width - 1) / 2.0
        cy = (self.height - 1) / 2.0
        r = np.sqrt((self.xx - cx) ** 2 + (self.yy - cy) ** 2)
        ring_r = u * (self._scale * 0.55)
        ring_w = max(0.8, self._scale * 0.06)
        amp = (1.0 - u) ** 2 * 1.1 * np.exp(-((r - ring_r) ** 2) / (2.0 * ring_w * ring_w))
        # Hue cycles per pulse; saturated near-white on the leading edge.
        hue = float(self.pulse_hues[idx % len(self.pulse_hues)])
        h_field = np.full_like(amp, hue, dtype=np.float32)
        s_field = np.full_like(amp, 0.45, dtype=np.float32)  # pale, near-white
        return _hsv_to_rgb_array(h_field, s_field, amp.astype(np.float32)).astype(np.float32)

    # ---- Composite --------------------------------------------------------

    def generate_frame(self, time: float) -> np.ndarray:
        nebula = self._layer_nebula(time)
        dust = self._layer_dust(time)
        far = self._layer_stars(time, near=False)
        near = self._layer_stars(time, near=True)
        pulse = self._layer_pulse(time)
        # Additive composite (clip after).
        frame = nebula + dust + far + near + pulse
        return np.clip(frame, 0.0, 255.0).astype(np.uint8)


class FireworksShow(ProceduralAnimation):
    """A complete fireworks show on a black sky.

    Tracers ascend from a horizon at the bottom, decelerate to an apex,
    and burst into one of several effect types. The show progresses
    through four phases over a configurable duration:

        slow start  - sparse single bursts, simple peonies
        variety     - all effect types, occasional doubles
        build       - faster cadence, multi-break shells common
        FINALE      - rapid fire, stacked, the works

    Then loops. Particle physics is fully vectorized; one numpy update
    per frame drives every particle's position, velocity and life.

    Effect types implemented:
        peony          - clean radial sparks, single color
        chrysanthemum  - radial sparks with longer life and trails
        willow         - heavy gravity, drooping streamers
        ring           - particles fired in a ring
        crossette      - sparks that split into mini-bursts mid-flight
        strobe         - rapid bright flashes from a center point
    """

    MAX_PARTICLES = 600

    # Particle 'kind' codes.
    K_TRACER = 0
    K_SPARK = 1        # standard burst spark
    K_HEAVY = 2        # willow - higher gravity, slower
    K_CROSS_SEED = 3   # crossette parent - splits when life expires
    K_STROBE = 4       # strobe spark - flashes via life modulation

    def __init__(self, width: int, height: int, fps: float = 30,
                 show_duration: float = 60.0,
                 horizon_y: float = 0.92,
                 seed: int = 7):
        super().__init__(width, height, fps)
        self._scale = float(min(width, height))
        x = np.arange(width, dtype=np.float32)
        y = np.arange(height, dtype=np.float32)
        self.xx, self.yy = np.meshgrid(x, y)

        self.show_duration = float(show_duration)
        self.horizon_y = float(horizon_y) * (self.height - 1)
        self._rng = np.random.default_rng(seed)

        # Gravity in pixels/sec^2 at this resolution. Tracers get a fraction
        # of this so they slow naturally to an apex; willows get more.
        self.g = 18.0 * self._scale / 80.0

        # Pre-allocated particle arrays (Structure-of-Arrays for speed).
        N = self.MAX_PARTICLES
        self.px = np.zeros(N, dtype=np.float32)
        self.py = np.zeros(N, dtype=np.float32)
        self.pvx = np.zeros(N, dtype=np.float32)
        self.pvy = np.zeros(N, dtype=np.float32)
        self.plife = np.zeros(N, dtype=np.float32)        # remaining (s)
        self.pmaxlife = np.ones(N, dtype=np.float32)
        self.phue = np.zeros(N, dtype=np.float32)
        self.psat = np.ones(N, dtype=np.float32)
        self.psize = np.zeros(N, dtype=np.float32)        # render sigma (px)
        self.pkind = np.zeros(N, dtype=np.int32)
        self.pgravity = np.zeros(N, dtype=np.float32)     # per-particle g mul

        # Per-tracer 'what to spawn when I expire' info.
        self.p_burst_kind = np.zeros(N, dtype='U16')
        self.p_burst_hue = np.zeros(N, dtype=np.float32)
        self.p_burst_size = np.zeros(N, dtype=np.float32)

        self._last_t = 0.0
        self._next_launch_t = 0.6
        self._show_t0 = 0.0

        # Hue palette for fireworks: bright saturated set.
        self._palette = np.array(
            [0.00, 0.06, 0.13, 0.30, 0.45, 0.55, 0.62, 0.78, 0.85, 0.92],
            dtype=np.float32,
        )

    # ---- Slot management -------------------------------------------------

    def _free_slots(self, n: int) -> np.ndarray:
        free = np.where(self.plife <= 0.0)[0]
        return free[:n]

    def _spawn_one(self, x, y, vx, vy, life, hue, sat, size, kind,
                   gmul=1.0, burst_kind='', burst_hue=0.0, burst_size=0.0):
        slot = self._free_slots(1)
        if len(slot) == 0:
            return
        i = int(slot[0])
        self.px[i] = x;    self.py[i] = y
        self.pvx[i] = vx;  self.pvy[i] = vy
        self.plife[i] = life
        self.pmaxlife[i] = life
        self.phue[i] = hue
        self.psat[i] = sat
        self.psize[i] = size
        self.pkind[i] = kind
        self.pgravity[i] = gmul
        self.p_burst_kind[i] = burst_kind
        self.p_burst_hue[i] = burst_hue
        self.p_burst_size[i] = burst_size

    # ---- Spawning helpers -----------------------------------------------

    def _launch_tracer(self, target_x: float, apex_y: float,
                       burst_kind: str, burst_hue: float, burst_size: float):
        """Send a tracer straight up from the horizon to apex_y."""
        # Start at target_x exactly so the tracer goes purely vertical
        # (no left-right drift visible on the strip).
        x0 = target_x
        # Vertical ballistics: vy0 = -sqrt(2 * g * (horizon - apex)) so vy
        # reaches zero exactly at apex_y. Negative = upward.
        dy = max(0.5, self.horizon_y - apex_y)
        vy0 = -np.sqrt(2.0 * self.g * dy)
        t_apex = -vy0 / self.g
        # Tracer is small - target ~half an LED at the output resolution.
        tracer_size = max(0.4, self._scale * 0.025)
        self._spawn_one(
            x=x0, y=self.horizon_y, vx=0.0, vy=vy0, life=t_apex,
            hue=0.13, sat=0.30, size=tracer_size,
            kind=self.K_TRACER, gmul=1.0,
            burst_kind=burst_kind, burst_hue=burst_hue, burst_size=burst_size,
        )

    def _spawn_burst(self, x: float, y: float, kind: str, hue: float,
                     size_mul: float = 1.0):
        """Spawn the spark cloud for a given burst type at (x, y)."""
        s = self._scale / 80.0
        # Particle render sigma. Tuned so a single spark covers about half
        # an LED at the output resolution after supersample averaging.
        size_px = max(0.5, self._scale * 0.045)

        # Speed scale: in pixels/sec at this resolution. Tuned so big bursts
        # cross most of the strip during their lifetime.
        if kind == 'peony':
            n = 24
            speed = self._rng.uniform(18.0, 26.0) * s * size_mul
            for i in range(n):
                ang = (2 * np.pi * i / n) + self._rng.uniform(-0.07, 0.07)
                spd = speed * self._rng.uniform(0.85, 1.15)
                self._spawn_one(
                    x=x, y=y, vx=spd * np.cos(ang), vy=spd * np.sin(ang),
                    life=self._rng.uniform(1.2, 1.8),
                    hue=(hue + self._rng.uniform(-0.02, 0.02)) % 1.0,
                    sat=1.0, size=size_px, kind=self.K_SPARK,
                )
        elif kind == 'chrysanthemum':
            n = 30
            speed = self._rng.uniform(20.0, 32.0) * s * size_mul
            for i in range(n):
                ang = (2 * np.pi * i / n) + self._rng.uniform(-0.05, 0.05)
                spd = speed * self._rng.uniform(0.7, 1.3)
                self._spawn_one(
                    x=x, y=y, vx=spd * np.cos(ang), vy=spd * np.sin(ang),
                    life=self._rng.uniform(1.8, 2.6),
                    hue=(hue + self._rng.uniform(-0.04, 0.04)) % 1.0,
                    sat=1.0, size=size_px, kind=self.K_SPARK,
                )
        elif kind == 'willow':
            n = 22
            speed = self._rng.uniform(15.0, 22.0) * s * size_mul
            for i in range(n):
                ang = (2 * np.pi * i / n) + self._rng.uniform(-0.06, 0.06)
                # Bias velocity slightly upward so droops feel right.
                spd = speed * self._rng.uniform(0.7, 1.2)
                self._spawn_one(
                    x=x, y=y,
                    vx=spd * np.cos(ang) * 0.7,
                    vy=spd * np.sin(ang) - 4.0 * s,
                    life=self._rng.uniform(2.4, 3.5),
                    hue=(hue + self._rng.uniform(-0.02, 0.02)) % 1.0,
                    sat=0.8, size=size_px,
                    kind=self.K_HEAVY, gmul=1.6,
                )
        elif kind == 'ring':
            n = 28
            speed = self._rng.uniform(22.0, 30.0) * s * size_mul
            jit = 0.05
            for i in range(n):
                ang = 2 * np.pi * i / n
                spd = speed * (1.0 + self._rng.uniform(-jit, jit))
                self._spawn_one(
                    x=x, y=y, vx=spd * np.cos(ang), vy=spd * np.sin(ang),
                    life=self._rng.uniform(1.2, 1.6),
                    hue=hue, sat=1.0, size=size_px, kind=self.K_SPARK,
                )
        elif kind == 'crossette':
            # Big slow seeds that split into mini-bursts after ~0.6s.
            n = 8
            speed = self._rng.uniform(16.0, 22.0) * s * size_mul
            seed_life = self._rng.uniform(0.5, 0.8)
            for i in range(n):
                ang = 2 * np.pi * i / n + self._rng.uniform(-0.04, 0.04)
                spd = speed * self._rng.uniform(0.9, 1.1)
                self._spawn_one(
                    x=x, y=y, vx=spd * np.cos(ang), vy=spd * np.sin(ang),
                    life=seed_life,
                    hue=hue, sat=1.0, size=size_px * 1.2,
                    kind=self.K_CROSS_SEED, gmul=0.6,
                    burst_kind='peony', burst_hue=hue, burst_size=0.5,
                )
        elif kind == 'strobe':
            n = 14
            speed = self._rng.uniform(10.0, 16.0) * s * size_mul
            for i in range(n):
                ang = 2 * np.pi * i / n + self._rng.uniform(-0.1, 0.1)
                spd = speed * self._rng.uniform(0.7, 1.3)
                self._spawn_one(
                    x=x, y=y, vx=spd * np.cos(ang), vy=spd * np.sin(ang),
                    life=self._rng.uniform(1.4, 2.0),
                    hue=hue, sat=0.05, size=size_px,
                    kind=self.K_STROBE, gmul=0.9,
                )

    def _random_hue(self) -> float:
        return float(self._palette[self._rng.integers(0, len(self._palette))])

    # ---- Show timeline ---------------------------------------------------

    def _spawn_for_time(self, t_show: float):
        """Time-based launching. t_show is seconds since show start."""
        if t_show < self._next_launch_t:
            return
        # Phase boundaries.
        D = self.show_duration
        finale_start = D * 0.85
        build_start = D * 0.6
        variety_start = D * 0.25

        if t_show >= finale_start:
            # FINALE: rapid fire, big multi-break combos.
            interval = self._rng.uniform(0.18, 0.40)
            count = self._rng.integers(1, 4)
            kinds = ['peony', 'chrysanthemum', 'willow', 'ring',
                     'crossette', 'strobe']
        elif t_show >= build_start:
            interval = self._rng.uniform(0.7, 1.2)
            count = self._rng.integers(1, 3)
            kinds = ['peony', 'chrysanthemum', 'willow', 'ring',
                     'crossette', 'strobe']
        elif t_show >= variety_start:
            interval = self._rng.uniform(1.4, 2.2)
            count = 1 if self._rng.random() < 0.7 else 2
            kinds = ['peony', 'chrysanthemum', 'willow', 'ring', 'strobe']
        else:
            interval = self._rng.uniform(2.4, 3.5)
            count = 1
            kinds = ['peony', 'chrysanthemum']

        self._next_launch_t = t_show + interval
        for _ in range(int(count)):
            kind = kinds[self._rng.integers(0, len(kinds))]
            # Mostly mid-height apexes; occasional very-high big shells.
            apex_y = self._rng.uniform(0.05, 0.40) * (self.height - 1)
            target_x = self._rng.uniform(0.20, 0.80) * (self.width - 1)
            hue = self._random_hue()
            # Most shells normal-size; some big ones that cross the sky.
            # Big-shell probability rises through the show.
            big_prob = (0.10 if t_show < variety_start else
                        0.20 if t_show < build_start else
                        0.35 if t_show < finale_start else
                        0.55)
            if self._rng.random() < big_prob:
                size_mul = self._rng.uniform(1.4, 1.9)
            else:
                size_mul = self._rng.uniform(0.8, 1.15)
            self._launch_tracer(target_x, apex_y, kind, hue, size_mul)

    # ---- Physics ---------------------------------------------------------

    def _update(self, dt: float):
        if dt <= 0:
            return
        alive = self.plife > 0.0
        # Move.
        self.px[alive] += self.pvx[alive] * dt
        self.py[alive] += self.pvy[alive] * dt
        # Gravity (per-particle multiplier so willows sag).
        self.pvy[alive] += self.g * self.pgravity[alive] * dt
        # Mild air drag for sparks so they don't streak forever.
        drag = 0.92 ** dt if dt < 1.0 else 0.5
        self.pvx[alive] *= drag
        # Life.
        prev_life = self.plife.copy()
        self.plife[alive] -= dt

        # Tracers that just expired -> trigger their burst at current pos.
        just_died_tracers = (
            (prev_life > 0.0) & (self.plife <= 0.0) & (self.pkind == self.K_TRACER)
        )
        if np.any(just_died_tracers):
            for idx in np.where(just_died_tracers)[0]:
                self._spawn_burst(
                    float(self.px[idx]), float(self.py[idx]),
                    str(self.p_burst_kind[idx]),
                    float(self.p_burst_hue[idx]),
                    float(self.p_burst_size[idx]),
                )

        # Crossette seeds that just expired -> mini-burst at current pos.
        just_died_seeds = (
            (prev_life > 0.0) & (self.plife <= 0.0) & (self.pkind == self.K_CROSS_SEED)
        )
        if np.any(just_died_seeds):
            for idx in np.where(just_died_seeds)[0]:
                # Smaller secondary burst.
                self._spawn_burst(
                    float(self.px[idx]), float(self.py[idx]),
                    str(self.p_burst_kind[idx]) or 'peony',
                    float(self.p_burst_hue[idx]),
                    0.4,
                )

    # ---- Rendering -------------------------------------------------------

    def _render(self) -> np.ndarray:
        frame = np.zeros((self.height, self.width, 3), dtype=np.float32)

        # Horizon: dim warm glow on the bottom-most row(s). Acts as a
        # "ground line" the tracers launch from. Always visible so the
        # show has a sense of place even between bursts.
        h_row = int(round(self.horizon_y))
        if 0 <= h_row < self.height:
            # Hot-orange glow that's brightest on the horizon row and
            # falls off above it within ~1.5 LEDs.
            band = max(1.0, self._scale * 0.04)
            dy = self.yy - self.horizon_y
            base = np.clip(np.exp(-(dy * dy) / (2.0 * band * band)), 0.0, 1.0)
            # Only on/below the horizon line (don't bleed too far up).
            base = np.where(self.yy >= self.horizon_y - band * 1.2, base, 0.0)
            # Warm dim color: hue ~0.05 (orange), low sat for dusky feel.
            h_field = np.full_like(base, 0.05, dtype=np.float32)
            s_field = np.full_like(base, 0.55, dtype=np.float32)
            v_field = (base * 0.18).astype(np.float32)  # dim
            frame += _hsv_to_rgb_array(
                h_field.astype(np.float32), s_field, v_field
            ).astype(np.float32)

        alive = np.where(self.plife > 0.0)[0]
        if alive.size == 0:
            return np.clip(frame, 0.0, 255.0).astype(np.uint8)

        for i in alive:
            x = float(self.px[i]); y = float(self.py[i])
            if x < -3 or x > self.width + 3 or y < -3 or y > self.height + 3:
                continue
            sigma = max(0.6, float(self.psize[i]))
            kind = int(self.pkind[i])
            life_frac = float(self.plife[i] / max(0.001, self.pmaxlife[i]))
            # Brightness profile per kind:
            if kind == self.K_TRACER:
                # Bright nearly constant; slight fade near apex.
                amp = 0.85 + 0.15 * (1.0 - life_frac)
                hue = float(self.phue[i])
                sat = float(self.psat[i])
            elif kind == self.K_SPARK:
                # Quick bright flash, fades to dim ember.
                amp = life_frac * (0.7 + 0.3 * (1.0 - life_frac))
                hue = float(self.phue[i])
                sat = float(self.psat[i])
            elif kind == self.K_HEAVY:
                # Willow: stays warm, fades slowly to amber.
                amp = life_frac * 0.85
                hue = (float(self.phue[i]) + 0.05 * (1.0 - life_frac)) % 1.0
                sat = float(self.psat[i])
            elif kind == self.K_CROSS_SEED:
                amp = 0.9
                hue = float(self.phue[i])
                sat = 1.0
            elif kind == self.K_STROBE:
                # Rapid on/off flicker via fast sine on remaining life.
                flicker = 0.5 + 0.5 * np.sin(life_frac * 60.0)
                amp = life_frac * flicker
                hue = float(self.phue[i])
                sat = 0.05
            else:
                amp = life_frac
                hue = float(self.phue[i])
                sat = float(self.psat[i])

            if amp < 0.02:
                continue

            # Splat into a small bounding box only.
            r_radius = int(np.ceil(sigma * 3.0))
            x0 = max(0, int(x) - r_radius)
            x1 = min(self.width, int(x) + r_radius + 1)
            y0 = max(0, int(y) - r_radius)
            y1 = min(self.height, int(y) + r_radius + 1)
            if x1 <= x0 or y1 <= y0:
                continue
            sub_xx = self.xx[y0:y1, x0:x1]
            sub_yy = self.yy[y0:y1, x0:x1]
            d2 = (sub_xx - x) ** 2 + (sub_yy - y) ** 2
            g = amp * np.exp(-d2 / (2.0 * sigma * sigma))
            h = np.full_like(g, hue, dtype=np.float32)
            s = np.full_like(g, sat, dtype=np.float32)
            rgb = _hsv_to_rgb_array(h, s, g.astype(np.float32)).astype(np.float32)
            frame[y0:y1, x0:x1] += rgb

        return np.clip(frame, 0.0, 255.0).astype(np.uint8)

    # ---- Frame entry point ----------------------------------------------

    def generate_frame(self, time: float) -> np.ndarray:
        # First call sets the show start; subsequent calls measure dt.
        if self._last_t == 0.0 and time > 0.0:
            self._last_t = time
            self._show_t0 = time
            return np.zeros((self.height, self.width, 3), dtype=np.uint8)

        dt = float(time) - self._last_t
        if dt < 0:
            # Time went backwards - reset.
            self._last_t = float(time)
            self._show_t0 = float(time)
            self._next_launch_t = float(time) - self._show_t0 + 0.6
            return np.zeros((self.height, self.width, 3), dtype=np.uint8)
        # Cap dt to avoid huge jumps after pauses.
        dt = min(dt, 0.1)
        self._last_t = float(time)

        # Loop the show.
        t_show = (float(time) - self._show_t0) % self.show_duration
        # When wrapping, give a half-second of quiet then restart launches.
        if t_show < 0.5 and self._next_launch_t > t_show + 1.5:
            self._next_launch_t = 0.6

        self._update(dt)
        self._spawn_for_time(t_show)
        return self._render()


class FlagMashup(ProceduralAnimation):
    """Cycles between a full Union Jack and a full USA flag, crossfading
    softly between the two. Each flag is rendered with a gentle fabric
    wave + twinkling stars (USA only).

    Cycle (configurable):
        hold Union Jack    (5s default)
        crossfade to USA   (1.5s)
        hold USA flag      (5s)
        crossfade to UK    (1.5s)
        repeat
    """

    BLUE = np.array([12, 35, 130], dtype=np.float32)
    RED = np.array([200, 30, 35], dtype=np.float32)
    WHITE = np.array([235, 235, 235], dtype=np.float32)

    def __init__(self, width: int, height: int, fps: float = 30,
                 hold_seconds: float = 5.0,
                 fade_seconds: float = 1.5,
                 num_stars: int = 12, seed: int = 76):
        super().__init__(width, height, fps)
        self._scale = float(min(width, height))
        x = np.arange(width, dtype=np.float32)
        y = np.arange(height, dtype=np.float32)
        self.xx, self.yy = np.meshgrid(x, y)

        self.hold = float(hold_seconds)
        self.fade = float(fade_seconds)
        # Total cycle: hold UK -> fade -> hold US -> fade -> repeat.
        self.cycle = 2.0 * (self.hold + self.fade)

        # Union Jack diagonal line widths (scaled to resolution).
        self.diag_white_w = max(0.6, self._scale * 0.11)
        self.diag_red_w = max(0.4, self._scale * 0.045)
        # Union Jack horizontal/vertical cross widths.
        self.cross_white_w = max(0.6, self._scale * 0.11)
        self.cross_red_w = max(0.4, self._scale * 0.045)

        # USA canton (top-left) covers ~40% width, ~45% height.
        self.canton_w = width * 0.40
        self.canton_h = height * 0.45

        # USA stripes: 7 visible horizontal bands so the alternation is
        # clearly red/white/red/white/red/white/red on a 10-tall strip.
        self.n_stripes = 7

        rng = np.random.default_rng(seed)
        self.num_stars = int(num_stars)
        # Stars placed inside the canton at fixed positions, twinkling
        # at independent rates.
        self.star_x = rng.uniform(0.5, self.canton_w - 0.5,
                                  self.num_stars).astype(np.float32)
        self.star_y = rng.uniform(0.4, self.canton_h - 0.5,
                                  self.num_stars).astype(np.float32)
        self.star_phase = rng.uniform(0, 2 * np.pi,
                                      self.num_stars).astype(np.float32)
        self.star_rate = rng.uniform(1.4, 3.2,
                                     self.num_stars).astype(np.float32)
        self.star_sigma = (rng.uniform(0.025, 0.040, self.num_stars)
                           * self._scale).astype(np.float32)
        self.star_amp = (rng.uniform(0.7, 1.0, self.num_stars)
                         * 230.0).astype(np.float32)

    @staticmethod
    def _smoothstep(u: float) -> float:
        u = max(0.0, min(1.0, u))
        return u * u * (3.0 - 2.0 * u)

    def _wave_dx(self, time: float) -> np.ndarray:
        wave_amp = self._scale * 0.022
        return wave_amp * np.sin(self.yy * 0.30 + time * 1.2)

    def _render_union_jack(self, time: float) -> np.ndarray:
        H, W = self.height, self.width
        sx = self.xx + self._wave_dx(time)
        sy = self.yy
        cy = (H - 1) * 0.5
        cx = (W - 1) * 0.5
        # Diagonals span corner to corner of the full panel.
        m = (H - 1) / max(1.0, W - 1)
        norm = np.sqrt(1.0 + m * m)
        d1 = np.abs((sy - cy) - m * (sx - cx)) / norm
        d2 = np.abs((sy - cy) + m * (sx - cx)) / norm
        d_diag = np.minimum(d1, d2)
        # Horizontal/vertical cross.
        d_cross = np.minimum(np.abs(sy - cy), np.abs(sx - cx))

        white_diag = d_diag < self.diag_white_w
        red_diag = d_diag < self.diag_red_w
        white_cross = d_cross < self.cross_white_w
        red_cross = d_cross < self.cross_red_w

        frame = np.broadcast_to(self.BLUE, (H, W, 3)).copy()
        # White layers first, then red on top so reds paint over their
        # corresponding white stripes.
        frame[white_diag] = self.WHITE
        frame[white_cross] = self.WHITE
        frame[red_diag] = self.RED
        frame[red_cross] = self.RED
        return frame

    def _render_usa_flag(self, time: float) -> np.ndarray:
        H, W = self.height, self.width
        sx = self.xx + self._wave_dx(time)
        sy = self.yy
        in_canton = (sy < self.canton_h) & (sx < self.canton_w)
        # 7 horizontal stripes so we get red/white/red/.../red on 10 rows.
        idx = np.floor((sy / max(1.0, H)) * self.n_stripes).astype(np.int32)
        idx = np.clip(idx, 0, self.n_stripes - 1)
        is_red = (idx % 2) == 0

        frame = np.zeros((H, W, 3), dtype=np.float32)
        red_mask = is_red & ~in_canton
        white_mask = (~is_red) & (~in_canton)
        frame[red_mask] = self.RED
        frame[white_mask] = self.WHITE
        frame[in_canton] = self.BLUE

        # Twinkling stars, only inside the canton.
        for i in range(self.num_stars):
            phase = float(self.star_phase[i])
            rate = float(self.star_rate[i])
            twink = 0.5 + 0.5 * np.sin(time * rate + phase)
            if twink < 0.30:
                continue
            sx_pos = float(self.star_x[i])
            sy_pos = float(self.star_y[i])
            sigma = max(0.5, float(self.star_sigma[i]))
            amp = float(self.star_amp[i]) * twink
            r2 = (self.xx - sx_pos) ** 2 + (self.yy - sy_pos) ** 2
            g = amp * np.exp(-r2 / (2.0 * sigma * sigma))
            g = np.where(in_canton, g, 0.0)
            frame[..., 0] += g
            frame[..., 1] += g
            frame[..., 2] += g * 0.85
        return frame

    def generate_frame(self, time: float) -> np.ndarray:
        t = float(time) % self.cycle
        # Phase boundaries.
        b1 = self.hold                 # end of UK hold
        b2 = self.hold + self.fade     # end of UK->US fade
        b3 = b2 + self.hold            # end of US hold
        # b3 .. cycle is US->UK fade.

        if t < b1:
            uk_a, us_a = 1.0, 0.0
        elif t < b2:
            u = self._smoothstep((t - b1) / self.fade)
            uk_a, us_a = 1.0 - u, u
        elif t < b3:
            uk_a, us_a = 0.0, 1.0
        else:
            u = self._smoothstep((t - b3) / self.fade)
            uk_a, us_a = u, 1.0 - u

        # Skip rendering whichever flag is at zero alpha.
        if us_a <= 0.0:
            frame = self._render_union_jack(time)
        elif uk_a <= 0.0:
            frame = self._render_usa_flag(time)
        else:
            uk = self._render_union_jack(time).astype(np.float32)
            us = self._render_usa_flag(time).astype(np.float32)
            frame = uk_a * uk + us_a * us
        return np.clip(frame, 0.0, 255.0).astype(np.uint8)


class AmbientField(ProceduralAnimation):
    """Slow flowing color-field engine for a 10x10 strip behind a diffuser.

    Purpose-built for diffused ambient light, NOT pixel-precise imagery:

      - Everything is low spatial frequency (features span several LEDs),
        because the diffuser blurs anything finer into mush anyway.
      - Motion is slow and organic (advection + domain warp).
      - Color carries the piece; the palette is the design.
      - Outputs float32 (sub-8-bit color) so the player's dithering can
        pull smooth gradients out of the panel's 8-bit channels.

    Subclass and set MOOD to pick a palette + motion preset.
    """

    MOOD = 'cosmic'

    # Cyclic palettes: (position 0..1, (r, g, b) 0..255). Designed to look
    # good at any field value and to wrap (last stop blends back to first).
    PALETTES = {
        'cosmic': [
            (0.00, (5, 2, 28)),
            (0.22, (40, 16, 110)),
            (0.42, (130, 30, 155)),
            (0.60, (225, 60, 140)),
            (0.80, (70, 60, 190)),
        ],
        'lava': [
            (0.00, (8, 0, 0)),
            (0.20, (95, 8, 0)),
            (0.42, (205, 30, 0)),
            (0.62, (255, 115, 12)),
            (0.82, (255, 205, 70)),
        ],
        'aurora': [
            (0.00, (0, 18, 42)),
            (0.25, (0, 85, 95)),
            (0.46, (20, 165, 115)),
            (0.66, (125, 225, 155)),
            (0.84, (205, 120, 175)),
        ],
        'color_field': [
            (0.00, (170, 55, 70)),
            (0.28, (200, 130, 60)),
            (0.52, (70, 85, 150)),
            (0.76, (150, 80, 145)),
        ],
    }

    # Per-mood motion: spatial frequencies (low = big features), domain-warp
    # amount, time-speed, flow bias (vx, vy in field-units/sec), and a
    # brightness floor so the field never goes fully dark.
    MOODS = {
        'cosmic':      dict(fx=1.6, fy=1.8, fd=1.2, warp=0.22, speed=1.0,
                            flow=(0.02, -0.015), vfloor=0.45),
        'lava':        dict(fx=1.4, fy=1.7, fd=1.3, warp=0.30, speed=0.8,
                            flow=(0.0, -0.06), vfloor=0.35),
        'aurora':      dict(fx=1.3, fy=1.0, fd=1.1, warp=0.18, speed=0.9,
                            flow=(0.05, 0.0), vfloor=0.40),
        'color_field': dict(fx=0.8, fy=0.9, fd=0.6, warp=0.10, speed=0.45,
                            flow=(0.01, 0.008), vfloor=0.55),
    }

    def __init__(self, width, height, fps=30, mood=None, speed=1.0, lut_n=512):
        super().__init__(width, height, fps)
        self.mood = mood or self.MOOD
        m = self.MOODS[self.mood]
        self.fx, self.fy, self.fd = m['fx'], m['fy'], m['fd']
        self.warp = m['warp']
        self.base_speed = m['speed'] * speed
        self.flow = m['flow']
        self.vfloor = m['vfloor']
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.lut_n = lut_n
        self.lut = self._build_lut(self.PALETTES[self.mood], lut_n)

    @staticmethod
    def _build_lut(stops, n):
        stops = sorted(stops)
        pos = np.array([p for p, _ in stops] + [1.0 + stops[0][0]],
                       dtype=np.float64)
        lut = np.zeros((n, 3), dtype=np.float32)
        q = np.linspace(0.0, 1.0, n, endpoint=False)
        for ch in range(3):
            vals = np.array([c[ch] for _, c in stops] + [stops[0][1][ch]],
                            dtype=np.float64)
            lut[:, ch] = np.interp(q, pos, vals).astype(np.float32)
        return lut

    def _fields(self, t):
        s = self.base_speed
        fx_, fy_ = self.flow
        # Advect (slow flow) + domain-warp for organic, non-repeating motion.
        x = self.xn + fx_ * t
        y = self.yn + fy_ * t
        wx = self.warp * np.sin(2 * np.pi * (self.yn * 0.9) + t * 0.13 * s)
        wy = self.warp * np.cos(2 * np.pi * (self.xn * 0.9) + t * 0.11 * s)
        xx = x + wx
        yy = y + wy
        # Color field: 3 low-frequency waves -> 0..1.
        a = np.sin(2 * np.pi * (xx * self.fx) + t * 0.05 * s)
        b = np.sin(2 * np.pi * (yy * self.fy) - t * 0.043 * s)
        c = np.sin(2 * np.pi * ((xx + yy) * self.fd) + t * 0.031 * s)
        color_f = (a + b + c) / 3.0
        # The sum-of-sines clusters near the middle; expand its contrast with
        # tanh so the field actually travels to the vivid ends of the palette
        # instead of hovering in the washed-out midtones.
        color_f = 0.5 + 0.5 * np.tanh(color_f * 2.4)
        # Brightness field: different slow combo -> vfloor..1 (gives depth).
        d = np.sin(2 * np.pi * (xx * 0.7) - t * 0.027 * s)
        e = np.sin(2 * np.pi * (yy * 0.6) + t * 0.019 * s)
        bright_f = 0.5 + 0.5 * (0.5 * (d + e))
        bright_f = self.vfloor + (1.0 - self.vfloor) * bright_f
        return color_f.astype(np.float32), bright_f.astype(np.float32)

    def generate_frame(self, time):
        t = float(time)
        color_f, bright_f = self._fields(t)
        breathe = 0.88 + 0.12 * np.sin(t * 0.08 * self.base_speed)
        # Map color field through the palette LUT with linear interpolation
        # (continuous color = no stepping before dithering even gets a turn).
        fp = color_f * self.lut_n
        i0 = np.floor(fp).astype(np.int32) % self.lut_n
        frac = (fp - np.floor(fp)).astype(np.float32)[..., None]
        i1 = (i0 + 1) % self.lut_n
        col = self.lut[i0] * (1.0 - frac) + self.lut[i1] * frac
        # Saturation boost: push each pixel away from its own gray level to
        # counteract the dulling that linear RGB interpolation introduces
        # between hue stops. Keeps the colors vivid, not pastel/washed.
        gray = col.mean(axis=2, keepdims=True)
        col = gray + (col - gray) * 1.35
        col = np.clip(col, 0.0, 255.0)
        out = col * (bright_f[..., None] * breathe)
        # Return float32 (0..255) so the player can dither for smoothness.
        return out.astype(np.float32)


class AmbientCosmic(AmbientField):
    """Ambient cosmic nebula - slow indigo/violet/magenta/cyan flow."""
    MOOD = 'cosmic'


class AmbientLava(AmbientField):
    """Ambient liquid lava - warm molten amber/crimson/gold morphing."""
    MOOD = 'lava'


class AmbientAurora(AmbientField):
    """Ambient aurora/tides - flowing teal/green/blue with pink edges."""
    MOOD = 'aurora'


class AmbientColorField(AmbientField):
    """Ambient color-field - Rothko-style slow breathing color washes."""
    MOOD = 'color_field'


# --- Shared helpers for the structured ambient set -------------------------

def _build_palette_lut(stops, n=512):
    """Cyclic palette -> (n, 3) float32 LUT. stops: [(pos0..1, (r,g,b)), ...]."""
    stops = sorted(stops)
    pos = np.array([p for p, _ in stops] + [1.0 + stops[0][0]], dtype=np.float64)
    lut = np.zeros((n, 3), dtype=np.float32)
    q = np.linspace(0.0, 1.0, n, endpoint=False)
    for ch in range(3):
        vals = np.array([c[ch] for _, c in stops] + [stops[0][1][ch]],
                        dtype=np.float64)
        lut[:, ch] = np.interp(q, pos, vals).astype(np.float32)
    return lut


_LUT_PLANES = {}


def _lut_planes(lut):
    """The (n, 3) palette table as three rows (3, n), made once per table."""
    hit = _LUT_PLANES.get(id(lut))
    if hit is None or hit[0] is not lut:
        if len(_LUT_PLANES) > 64:
            _LUT_PLANES.clear()
        hit = _LUT_PLANES[id(lut)] = (lut, np.ascontiguousarray(lut.T))
    return hit[1]


def _map_lut(lut, field):
    """Map a (H, W) field in 0..1 through a cyclic LUT with linear interp."""
    n = lut.shape[0]
    fp = field * n
    fl = np.floor(fp)
    i0 = fl.astype(np.int32) % n
    frac = (fp - fl).astype(np.float32)
    i1 = (i0 + 1) % n
    if field.ndim != 2:
        frac = frac[..., None]
        return lut[i0] * (1.0 - frac) + lut[i1] * frac
    # Same sums as above, done one colour plane at a time and put back as
    # r,g,b pixels at the end: about three times quicker, same numbers.
    planes = _lut_planes(lut)
    col = planes[:, i0] * (1.0 - frac) + planes[:, i1] * frac
    return np.ascontiguousarray(col.transpose(1, 2, 0))


def _sat_boost(col, amt=1.3):
    """Push each pixel away from its own gray for vividness."""
    gray = col.mean(axis=2, keepdims=True)
    return np.clip(gray + (col - gray) * amt, 0.0, 255.0)


# Named cyclic palettes - any noise field can be run through any of these
# via the player's --palette flag.
NAMED_PALETTES = {
    'cosmic':     [(0.00, (5, 2, 28)), (0.22, (40, 16, 110)), (0.42, (130, 30, 155)),
                   (0.60, (225, 60, 140)), (0.80, (70, 60, 190))],
    'lava':       [(0.00, (8, 0, 0)), (0.20, (95, 8, 0)), (0.42, (205, 30, 0)),
                   (0.62, (255, 115, 12)), (0.82, (255, 205, 70))],
    'aurora':     [(0.00, (0, 18, 42)), (0.25, (0, 85, 95)), (0.46, (20, 165, 115)),
                   (0.66, (125, 225, 155)), (0.84, (205, 120, 175))],
    'colorfield': [(0.00, (170, 55, 70)), (0.28, (200, 130, 60)),
                   (0.52, (70, 85, 150)), (0.76, (150, 80, 145))],
    'sky':        [(0.00, (10, 15, 50)), (0.40, (60, 40, 120)),
                   (0.70, (200, 90, 140)), (0.90, (255, 180, 120))],
    'caustic':    [(0.00, (0, 10, 30)), (0.50, (0, 90, 120)),
                   (0.80, (40, 190, 200)), (1.00, (220, 255, 255))],
    'ink':        [(0.00, (4, 2, 16)), (0.40, (50, 10, 90)), (0.65, (150, 25, 140)),
                   (0.85, (70, 90, 210)), (0.95, (235, 220, 255))],
    'smoke':      [(0.00, (8, 8, 14)), (0.45, (60, 55, 80)),
                   (0.70, (130, 120, 155)), (0.90, (215, 205, 230))],
    'fire':       [(0.00, (2, 0, 0)), (0.30, (120, 10, 0)), (0.60, (240, 60, 0)),
                   (0.80, (255, 170, 30)), (0.95, (255, 240, 180))],
    'forest':     [(0.00, (2, 15, 8)), (0.40, (20, 80, 30)), (0.70, (120, 180, 60)),
                   (0.90, (220, 230, 140))],
    'sunset':     [(0.00, (20, 10, 60)), (0.35, (180, 40, 90)),
                   (0.60, (255, 110, 60)), (0.85, (255, 200, 110))],
    'ice':        [(0.00, (4, 10, 30)), (0.40, (20, 90, 140)),
                   (0.70, (120, 200, 230)), (0.95, (235, 250, 255))],
    'mono':       [(0.00, (5, 5, 8)), (0.50, (185, 190, 205))],
}


def _resolve_palette(name, default):
    """Return the named palette's stops, or `default` if name is unknown/None."""
    if name and name in NAMED_PALETTES:
        return NAMED_PALETTES[name]
    return default


class AmbientRipples(ProceduralAnimation):
    """Concentric color rings expanding from center - calm, ordered, pond-like."""

    PALETTE = [(0.00, (4, 6, 32)), (0.30, (0, 80, 150)), (0.55, (0, 185, 205)),
               (0.78, (190, 245, 255)), (0.90, (180, 55, 165))]

    def __init__(self, width, height, fps=30, speed=1.0, rings=2.4):
        super().__init__(width, height, fps)
        cx, cy = (width - 1) / 2.0, (height - 1) / 2.0
        xx, yy = np.meshgrid(np.arange(width, dtype=np.float32),
                             np.arange(height, dtype=np.float32))
        self.r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / max(
            1.0, np.sqrt(cx * cx + cy * cy))
        self.rings = rings
        self.speed = speed
        self.lut = _build_palette_lut(self.PALETTE)

    def generate_frame(self, time):
        t = float(time)
        phase = self.r * self.rings - t * 0.18 * self.speed
        col = _map_lut(self.lut, phase % 1.0)
        ringv = 0.55 + 0.45 * np.sin(2 * np.pi * phase)
        col = _sat_boost(col, 1.3)
        return (col * ringv[..., None]).astype(np.float32)


class AmbientSpiral(ProceduralAnimation):
    """Slow rotating spiral arms, hue varying along the arm. Ordered, hypnotic."""

    PALETTE = [(0.00, (8, 2, 35)), (0.25, (60, 18, 140)), (0.50, (180, 40, 170)),
               (0.72, (235, 80, 130)), (0.88, (60, 80, 200))]

    def __init__(self, width, height, fps=30, speed=1.0, arms=2.0, twist=2.5):
        super().__init__(width, height, fps)
        cx, cy = (width - 1) / 2.0, (height - 1) / 2.0
        xx, yy = np.meshgrid(np.arange(width, dtype=np.float32),
                             np.arange(height, dtype=np.float32))
        self.theta = np.arctan2(yy - cy, xx - cx) / (2.0 * np.pi)  # -0.5..0.5
        self.r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / max(
            1.0, np.sqrt(cx * cx + cy * cy))
        self.arms = arms
        self.twist = twist
        self.speed = speed
        self.lut = _build_palette_lut(self.PALETTE)

    def generate_frame(self, time):
        t = float(time)
        phase = self.arms * self.theta + self.r * self.twist - t * 0.20 * self.speed
        col = _map_lut(self.lut, phase % 1.0)
        # Soft radial vignette so the center reads as the spiral's hub.
        vign = np.clip(1.0 - 0.5 * self.r * self.r, 0.25, 1.0)
        col = _sat_boost(col, 1.3)
        return (col * vign[..., None]).astype(np.float32)


class AmbientSweep(ProceduralAnimation):
    """A color gradient that slowly rotates across the panel. Minimal, ordered."""

    PALETTE = [(0.00, (10, 40, 90)), (0.25, (20, 140, 150)),
               (0.50, (120, 60, 180)), (0.72, (230, 70, 140)),
               (0.88, (240, 150, 60))]

    def __init__(self, width, height, fps=30, speed=1.0):
        super().__init__(width, height, fps)
        xn = np.linspace(-0.5, 0.5, width, dtype=np.float32)
        yn = np.linspace(-0.5, 0.5, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.speed = speed
        self.lut = _build_palette_lut(self.PALETTE)

    def generate_frame(self, time):
        t = float(time)
        angle = t * 0.10 * self.speed
        proj = self.xn * np.cos(angle) + self.yn * np.sin(angle)  # ~ -0.7..0.7
        field = (proj * 1.3 + t * 0.07 * self.speed) % 1.0
        col = _map_lut(self.lut, field)
        breathe = 0.85 + 0.15 * np.sin(t * 0.12 * self.speed)
        col = _sat_boost(col, 1.25)
        return (col * breathe).astype(np.float32)


class AmbientBloom(ProceduralAnimation):
    """A glowing center that breathes outward and shifts hue. Symmetric, calm."""

    PALETTE = [(0.00, (40, 4, 30)), (0.30, (180, 30, 40)), (0.55, (240, 120, 30)),
               (0.78, (250, 210, 120)), (0.92, (230, 120, 160))]

    def __init__(self, width, height, fps=30, speed=1.0):
        super().__init__(width, height, fps)
        cx, cy = (width - 1) / 2.0, (height - 1) / 2.0
        xx, yy = np.meshgrid(np.arange(width, dtype=np.float32),
                             np.arange(height, dtype=np.float32))
        self.r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / max(
            1.0, np.sqrt(cx * cx + cy * cy))
        self.speed = speed
        self.lut = _build_palette_lut(self.PALETTE)

    def generate_frame(self, time):
        t = float(time)
        breathe = 0.5 + 0.5 * np.sin(t * 0.30 * self.speed)
        # Bloom radius grows/shrinks with the breath.
        radius = 0.35 + 0.5 * breathe
        bright = np.clip(1.15 - self.r / radius, 0.0, 1.0)
        field = (self.r * 0.8 - t * 0.05 * self.speed) % 1.0
        col = _map_lut(self.lut, field)
        col = _sat_boost(col, 1.3)
        return (col * bright[..., None]).astype(np.float32)


class AmbientBlobs(ProceduralAnimation):
    """Contained multi-colored blobs. Globs bounce inside the box and merge;
    each carries its own (stable) hue and the whole palette drifts slowly, so
    colors are varied but coherent - not flickery.
    """

    PALETTE = [
        (0.00, (30, 12, 90)),     # deep indigo
        (0.18, (150, 30, 165)),   # magenta
        (0.36, (235, 55, 95)),    # red-pink
        (0.54, (245, 135, 30)),   # orange
        (0.72, (240, 215, 70)),   # gold
        (0.86, (40, 190, 150)),   # teal
    ]

    def __init__(self, width, height, fps=30, speed=1.0, num_blobs=6,
                 color_speed=1.0, hue_spread=0.6, seed=3):
        super().__init__(width, height, fps)
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.n = int(num_blobs)
        self.speed = speed
        self.color_speed = float(color_speed)
        self.hue_spread = float(hue_spread)
        self.margin = 0.14
        rng = np.random.default_rng(seed)
        self.bx0 = rng.uniform(0.25, 0.75, self.n).astype(np.float32)
        self.by0 = rng.uniform(0.25, 0.75, self.n).astype(np.float32)
        vx = rng.uniform(0.05, 0.11, self.n) * rng.choice([-1, 1], self.n)
        vy = rng.uniform(0.05, 0.11, self.n) * rng.choice([-1, 1], self.n)
        self.bvx = vx.astype(np.float32)
        self.bvy = vy.astype(np.float32)
        self.br = rng.uniform(0.15, 0.21, self.n).astype(np.float32)
        # Static per-blob hue offsets (no independent drift -> not flickery).
        self.bhue = rng.uniform(0.0, 1.0, self.n).astype(np.float32)
        self.lut = _build_palette_lut(self.PALETTE)

    @staticmethod
    def _reflect(p, lo, hi):
        span = hi - lo
        q = np.mod(p - lo, 2.0 * span)
        return lo + (span - np.abs(q - span))

    def generate_frame(self, time):
        tt = float(time) * self.speed
        lo, hi = self.margin, 1.0 - self.margin
        field = np.zeros_like(self.xn)
        hue_acc = np.zeros_like(self.xn)
        for i in range(self.n):
            bx = self._reflect(self.bx0[i] + self.bvx[i] * tt, lo, hi)
            by = self._reflect(self.by0[i] + self.bvy[i] * tt, lo, hi)
            d2 = (self.xn - bx) ** 2 + (self.yn - by) ** 2
            w = (self.br[i] ** 2) / (d2 + 0.0025)
            field += w
            hue_acc += w * self.bhue[i]        # stable per-blob hue
        m = np.tanh(field / self.n * 1.5)
        blob_hue = hue_acc / (field + 1e-4)
        base_hue = tt * 0.015 * self.color_speed
        hue = (base_hue + m * self.hue_spread * 0.5 + blob_hue * 0.5) % 1.0
        col = _sat_boost(_map_lut(self.lut, hue), 1.25)
        out = col * (0.45 + 0.55 * m)[..., None]
        return out.astype(np.float32)


class AmbientLavaLamp(ProceduralAnimation):
    """Classic lava lamp: warm globules drifting through a dark blue/violet
    ether. One continuous scene - no phases, no colour swapping.

    Globs are CONTAINED: they bounce off the walls (triangle-wave reflection,
    never wrapping or teleporting) and merge via metaball field addition,
    growing when they meet and separating as they pass. Blob colour is shaded
    by field depth, so cores glow gold while edges stay deep red.
    """

    # Warm blob gradient: dark red edge -> red -> orange -> gold core.
    BLOB = [(0.00, (60, 6, 4)), (0.42, (190, 34, 12)),
            (0.72, (245, 110, 24)), (0.95, (255, 200, 90))]
    # Cool ether, two shades so the background drifts instead of sitting flat.
    ETHER_A = np.array([10, 8, 42], np.float32)      # deep blue
    ETHER_B = np.array([34, 12, 62], np.float32)     # violet

    def __init__(self, width, height, fps=30, speed=1.0, num_blobs=5,
                 feather=0.13, blob_size=0.78, seed=3):
        super().__init__(width, height, fps)
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.n = int(num_blobs)
        self.speed = float(speed)
        self.feather = max(0.04, float(feather))
        self.margin = 0.14
        rng = np.random.default_rng(seed)
        self.bx0 = rng.uniform(0.25, 0.75, self.n).astype(np.float32)
        self.by0 = rng.uniform(0.25, 0.75, self.n).astype(np.float32)
        # Gentle drift - slow enough that motion reads as smooth, not stepped.
        vx = rng.uniform(0.020, 0.042, self.n) * rng.choice([-1, 1], self.n)
        vy = rng.uniform(0.017, 0.036, self.n) * rng.choice([-1, 1], self.n)
        self.bvx = vx.astype(np.float32)
        self.bvy = vy.astype(np.float32)
        self.br = (rng.uniform(0.15, 0.21, self.n)
                   * float(blob_size)).astype(np.float32)
        self.lut = _build_palette_lut(self.BLOB)

    @staticmethod
    def _reflect(p, lo, hi):
        """Fold an unbounded position into [lo, hi] as a triangle wave -
        a perfect elastic wall bounce, no state required."""
        span = hi - lo
        q = np.mod(p - lo, 2.0 * span)
        return lo + (span - np.abs(q - span))

    def generate_frame(self, time):
        tt = float(time) * self.speed
        lo, hi = self.margin, 1.0 - self.margin

        field = np.zeros_like(self.xn)
        for i in range(self.n):
            bx = self._reflect(self.bx0[i] + self.bvx[i] * tt, lo, hi)
            by = self._reflect(self.by0[i] + self.bvy[i] * tt, lo, hi)
            d2 = (self.xn - bx) ** 2 + (self.yn - by) ** 2
            field += (self.br[i] ** 2) / (d2 + 0.0025)
        m = np.tanh(field / self.n * 1.5)

        # Ether: slow large-scale drift between two cool shades.
        w = 0.5 + 0.5 * np.sin(2.0 * np.pi *
                               (self.xn * 0.5 + self.yn * 0.35) + tt * 0.09)
        ether = (self.ETHER_A[None, None] * (1.0 - w[..., None])
                 + self.ETHER_B[None, None] * w[..., None])

        blob = _sat_boost(_map_lut(self.lut, np.clip(m * 1.15, 0.02, 0.98)), 1.25)

        # Feathered coverage: tight enough to read as a defined glob, soft
        # enough that the edge carries sub-pixel position and glides.
        a = np.clip((m - 0.44) / self.feather, 0.0, 1.0)
        a = a * a * (3.0 - 2.0 * a)
        a3 = a[..., None]
        return (ether * (1.0 - a3) + blob * a3).astype(np.float32)


class _ValueNoise3D:
    """Tileable 3D value noise. Sampling the 3rd axis with time gives smooth,
    seamless animation; the lattice wraps mod L so there are no seams."""

    def __init__(self, L=16, seed=0):
        self.L = int(L)
        rng = np.random.default_rng(seed)
        self.G = rng.random((self.L, self.L, self.L)).astype(np.float32)
        self._layers = {}       # (z0, w) -> lattice blended at that depth

    def sample(self, x, y, z):
        if np.ndim(z) == 0:
            return self._sample_layer(x, y, z)
        L = self.L
        xi = np.floor(x); yi = np.floor(y); zi = np.floor(z)
        xf = (x - xi).astype(np.float32)
        yf = (y - yi).astype(np.float32)
        zf = (z - zi).astype(np.float32)
        u = xf * xf * (3.0 - 2.0 * xf)
        v = yf * yf * (3.0 - 2.0 * yf)
        w = zf * zf * (3.0 - 2.0 * zf)
        x0 = xi.astype(np.int64) % L; x1 = (x0 + 1) % L
        y0 = yi.astype(np.int64) % L; y1 = (y0 + 1) % L
        z0 = zi.astype(np.int64) % L; z1 = (z0 + 1) % L
        G = self.G
        c000 = G[x0, y0, z0]; c100 = G[x1, y0, z0]
        c010 = G[x0, y1, z0]; c110 = G[x1, y1, z0]
        c001 = G[x0, y0, z1]; c101 = G[x1, y0, z1]
        c011 = G[x0, y1, z1]; c111 = G[x1, y1, z1]
        x00 = c000 * (1 - u) + c100 * u
        x10 = c010 * (1 - u) + c110 * u
        x01 = c001 * (1 - u) + c101 * u
        x11 = c011 * (1 - u) + c111 * u
        y0_ = x00 * (1 - v) + x10 * v
        y1_ = x01 * (1 - v) + x11 * v
        return (y0_ * (1 - w) + y1_ * w).astype(np.float32)

    def _sample_layer(self, x, y, z):
        """sample() when z is one number for the whole picture, which is how
        every animation here calls it (z is time). The two lattice layers
        either side of z are blended first, into one small table, so each
        pixel needs 4 lookups and 3 blends instead of 8 and 7. Same values
        as the general path to within float rounding; about twice as fast,
        and this is where the noise animations spend most of their time."""
        L = self.L
        zi = math.floor(z)
        zf = np.float32(z - zi)
        w = zf * zf * (np.float32(3.0) - np.float32(2.0) * zf)
        z0 = int(zi) % L
        layer = self._layers.get((z0, float(w)))
        if layer is None:
            if len(self._layers) >= 32:
                self._layers.clear()
            G = self.G
            layer = (G[:, :, z0] * (np.float32(1.0) - w)
                     + G[:, :, (z0 + 1) % L] * w).ravel()
            self._layers[(z0, float(w))] = layer
        xi = np.floor(x); yi = np.floor(y)
        xf = (x - xi).astype(np.float32, copy=False)
        yf = (y - yi).astype(np.float32, copy=False)
        u = xf * xf * (3.0 - 2.0 * xf)
        v = yf * yf * (3.0 - 2.0 * yf)
        x0 = xi.astype(np.intp); y0 = yi.astype(np.intp)
        if L & (L - 1) == 0:
            # L is a power of two: "& (L - 1)" wraps exactly as "% L" does,
            # negatives included, and is several times quicker.
            m = L - 1
            x0 &= m; y0 &= m
            x1 = x0 + 1; x1 &= m
            y1 = y0 + 1; y1 &= m
        else:
            x0 %= L; y0 %= L
            x1 = (x0 + 1) % L; y1 = (y0 + 1) % L
        x0 *= L; x1 *= L
        um = 1 - u
        a = layer[x0 + y0] * um + layer[x1 + y0] * u
        b = layer[x0 + y1] * um + layer[x1 + y1] * u
        return (a * (1 - v) + b * v).astype(np.float32, copy=False)


def _fbm(noise, x, y, z, octaves=4, lac=2.0, gain=0.5):
    """Fractal Brownian motion: sum noise octaves -> organic 0..1 field."""
    amp, freq, total, norm = 1.0, 1.0, np.zeros_like(x), 0.0
    for _ in range(octaves):
        total = total + amp * noise.sample(x * freq, y * freq, z * freq)
        norm += amp
        amp *= gain
        freq *= lac
    return total / norm


class AmbientClouds(ProceduralAnimation):
    """Soft fractal clouds drifting - dreamy, low-contrast, dusk palette."""

    PALETTE = [(0.00, (10, 15, 50)), (0.40, (60, 40, 120)),
               (0.70, (200, 90, 140)), (0.90, (255, 180, 120))]

    def __init__(self, width, height, fps=30, speed=1.0, scale=2.0, seed=11,
                 palette=None):
        super().__init__(width, height, fps)
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.scale = scale
        self.speed = speed
        self.noise = _ValueNoise3D(16, seed)
        self.lut = _build_palette_lut(_resolve_palette(palette, self.PALETTE))

    def generate_frame(self, time):
        t = float(time)
        z = t * 0.06 * self.speed
        x = self.xn * self.scale + t * 0.02 * self.speed
        y = self.yn * self.scale
        f = _fbm(self.noise, x, y, z, octaves=4)
        f = np.clip((f - 0.5) * 1.5 + 0.5, 0.0, 1.0)
        col = _map_lut(self.lut, f)
        col = _sat_boost(col, 1.25)
        return (col * (0.55 + 0.45 * f)[..., None]).astype(np.float32)


class AmbientCaustics(ProceduralAnimation):
    """Underwater light caustics - bright shifting veins on deep water."""

    PALETTE = [(0.00, (0, 10, 30)), (0.50, (0, 90, 120)),
               (0.80, (40, 190, 200)), (1.00, (220, 255, 255))]

    def __init__(self, width, height, fps=30, speed=1.0, scale=2.2, seed=23,
                 palette=None, warp=1.0):
        super().__init__(width, height, fps)
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.scale = scale
        self.speed = speed
        self.warp = warp
        self.noise = _ValueNoise3D(16, seed)
        self.lut = _build_palette_lut(_resolve_palette(palette, self.PALETTE))

    def generate_frame(self, time):
        t = float(time)
        z = t * 0.08 * self.speed
        # Warp the sample coords with noise so the veins ripple organically.
        wa = 0.6 * self.warp
        wx = (_fbm(self.noise, self.xn * 1.3, self.yn * 1.3, z, 2) - 0.5) * wa
        wy = (_fbm(self.noise, self.xn * 1.3 + 5, self.yn * 1.3 + 5, z, 2) - 0.5) * wa
        n = _fbm(self.noise, self.xn * self.scale + wx + t * 0.03,
                 self.yn * self.scale + wy, z, octaves=3)
        # Bright thin network where the field crosses its midline.
        caustic = (1.0 - np.abs(2.0 * n - 1.0)) ** 3
        col = _map_lut(self.lut, np.clip(caustic, 0.0, 1.0))
        col = _sat_boost(col, 1.2)
        return col.astype(np.float32)


class AmbientInk(ProceduralAnimation):
    """Ink diffusing in water - domain-warped tendrils, slow and organic."""

    PALETTE = [(0.00, (4, 2, 16)), (0.40, (50, 10, 90)), (0.65, (150, 25, 140)),
               (0.85, (70, 90, 210)), (0.95, (235, 220, 255))]

    def __init__(self, width, height, fps=30, speed=1.0, scale=1.8, seed=37,
                 palette=None, warp=1.0):
        super().__init__(width, height, fps)
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.scale = scale
        self.speed = speed
        self.warp = warp
        self.noise = _ValueNoise3D(16, seed)
        self.lut = _build_palette_lut(_resolve_palette(palette, self.PALETTE))

    def generate_frame(self, time):
        t = float(time)
        z = t * 0.05 * self.speed
        s = self.scale
        wa = 3.5 * self.warp
        # Classic domain-warp fBm (warp the input of a warp) -> inky tendrils.
        q = _fbm(self.noise, self.xn * s, self.yn * s, z, 2)
        r = _fbm(self.noise, self.xn * s + wa * q + t * 0.02,
                 self.yn * s + wa * q, z + 0.3, 2)
        f = _fbm(self.noise, self.xn * s + wa * r, self.yn * s + wa * r, z, 3)
        # Normalize across the frame so the tendrils use the full range
        # (domain-warp fBm clusters tightly otherwise -> looked too dim).
        lo, hi = float(f.min()), float(f.max())
        f = (f - lo) / max(1e-3, hi - lo)
        col = _map_lut(self.lut, (f + t * 0.02) % 1.0)
        col = _sat_boost(col, 1.3)
        return (col * (0.45 + 0.55 * f)[..., None]).astype(np.float32)


class AmbientSmoke(ProceduralAnimation):
    """Drifting smoke rising and dissipating - cool gray-violet, soft."""

    PALETTE = [(0.00, (8, 8, 14)), (0.45, (60, 55, 80)),
               (0.70, (130, 120, 155)), (0.90, (215, 205, 230))]

    def __init__(self, width, height, fps=30, speed=1.0, scale=1.6, seed=51,
                 palette=None):
        super().__init__(width, height, fps)
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.scale = scale
        self.speed = speed
        self.noise = _ValueNoise3D(16, seed)
        self.lut = _build_palette_lut(_resolve_palette(palette, self.PALETTE))

    def generate_frame(self, time):
        t = float(time)
        z = t * 0.07 * self.speed
        # Upward drift (smoke rises) + a gentle domain warp.
        wx = (_fbm(self.noise, self.xn + 9, self.yn + 9, z, 2) - 0.5) * 0.5
        x = self.xn * self.scale + wx
        y = self.yn * self.scale + t * 0.14 * self.speed
        f = _fbm(self.noise, x, y, z, octaves=4)
        f = np.clip((f - 0.45) * 1.5 + 0.45, 0.0, 1.0)
        col = _map_lut(self.lut, f)
        col = _sat_boost(col, 1.15)
        return (col * (0.45 + 0.55 * f)[..., None]).astype(np.float32)


class AmbientMarble(ProceduralAnimation):
    """Marble veining - noise folded through a sine so it reads as stone veins."""

    PALETTE = NAMED_PALETTES['ink']

    def __init__(self, width, height, fps=30, speed=1.0, scale=1.6, seed=61,
                 palette=None, warp=1.0, veins=4.0):
        super().__init__(width, height, fps)
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.scale = scale
        self.speed = speed
        self.warp = warp
        self.veins = veins
        self.noise = _ValueNoise3D(16, seed)
        self.lut = _build_palette_lut(_resolve_palette(palette, self.PALETTE))

    def generate_frame(self, time):
        t = float(time)
        z = t * 0.05 * self.speed
        turb = _fbm(self.noise, self.xn * self.scale, self.yn * self.scale, z, 4)
        # Fold: position + turbulence through a sine -> sharp marble veins.
        f = 0.5 + 0.5 * np.sin(2 * np.pi * (
            self.xn * self.veins + (turb - 0.5) * 4.0 * self.warp))
        col = _map_lut(self.lut, f)
        col = _sat_boost(col, 1.25)
        return (col * (0.4 + 0.6 * f)[..., None]).astype(np.float32)


class AmbientPlasmaNoise(ProceduralAnimation):
    """High-contrast fractal plasma - vivid, energetic, full-field."""

    PALETTE = NAMED_PALETTES['cosmic']

    def __init__(self, width, height, fps=30, speed=1.0, scale=2.6, seed=71,
                 palette=None):
        super().__init__(width, height, fps)
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.scale = scale
        self.speed = speed
        self.noise = _ValueNoise3D(16, seed)
        self.lut = _build_palette_lut(_resolve_palette(palette, self.PALETTE))

    def generate_frame(self, time):
        t = float(time)
        z = t * 0.10 * self.speed
        f = _fbm(self.noise, self.xn * self.scale + t * 0.03,
                 self.yn * self.scale, z, octaves=5)
        # Cycle the palette with the field so colors churn -> plasma energy.
        col = _map_lut(self.lut, (f * 1.6 + t * 0.04) % 1.0)
        col = _sat_boost(col, 1.35)
        return (col * (0.55 + 0.45 * f)[..., None]).astype(np.float32)


class AmbientFlowingLava(ProceduralAnimation):
    """Molten flow - bright cracks of lava between dark crust, rising slowly."""

    PALETTE = NAMED_PALETTES['lava']

    def __init__(self, width, height, fps=30, speed=1.0, scale=2.0, seed=83,
                 palette=None, warp=1.0):
        super().__init__(width, height, fps)
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.scale = scale
        self.speed = speed
        self.warp = warp
        self.noise = _ValueNoise3D(16, seed)
        self.lut = _build_palette_lut(_resolve_palette(palette, self.PALETTE))

    def generate_frame(self, time):
        t = float(time)
        z = t * 0.05 * self.speed
        wx = (_fbm(self.noise, self.xn + 3, self.yn + 3, z, 2) - 0.5) * 0.5 * self.warp
        n = _fbm(self.noise, self.xn * self.scale + wx,
                 self.yn * self.scale + t * 0.10 * self.speed, z, octaves=3)
        # Ridged: bright thin cracks where the field crosses its midline.
        crust = np.abs(2.0 * n - 1.0)
        glow = (1.0 - crust) ** 2  # bright in the cracks
        # Map base noise to lava color, then push brightness into the cracks.
        col = _map_lut(self.lut, np.clip(n * 0.7 + glow * 0.5, 0.0, 1.0))
        col = _sat_boost(col, 1.25)
        return (col * (0.25 + 0.75 * glow)[..., None]).astype(np.float32)


class AmbientNebula(ProceduralAnimation):
    """Fractal nebula clouds with a scatter of slow-twinkling stars."""

    PALETTE = NAMED_PALETTES['cosmic']

    def __init__(self, width, height, fps=30, speed=1.0, scale=2.2, seed=97,
                 palette=None, num_stars=10):
        super().__init__(width, height, fps)
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.iyy, self.ixx = np.meshgrid(np.arange(width, dtype=np.float32),
                                         np.arange(height, dtype=np.float32),
                                         indexing='ij')
        self.scale = scale
        self.speed = speed
        self.noise = _ValueNoise3D(16, seed)
        self.lut = _build_palette_lut(_resolve_palette(palette, self.PALETTE))
        # Deterministic star field (coherent positions, not re-rolled).
        rng = np.random.default_rng(seed)
        self.n_stars = int(num_stars)
        self.sx = rng.uniform(0, width, self.n_stars).astype(np.float32)
        self.sy = rng.uniform(0, height, self.n_stars).astype(np.float32)
        self.sphase = rng.uniform(0, 2 * np.pi, self.n_stars).astype(np.float32)
        self.srate = rng.uniform(0.6, 1.8, self.n_stars).astype(np.float32)
        xx, yy = np.meshgrid(np.arange(width, dtype=np.float32),
                             np.arange(height, dtype=np.float32))
        self.xx, self.yy = xx, yy

    def generate_frame(self, time):
        t = float(time)
        z = t * 0.05 * self.speed
        f = _fbm(self.noise, self.xn * self.scale + t * 0.015,
                 self.yn * self.scale, z, octaves=4)
        f = np.clip((f - 0.5) * 1.4 + 0.5, 0.0, 1.0)
        col = _map_lut(self.lut, f)
        col = _sat_boost(col, 1.3)
        out = col * (0.45 + 0.55 * f)[..., None]
        # Add slow-twinkling stars on top.
        for i in range(self.n_stars):
            tw = 0.5 + 0.5 * np.sin(t * self.srate[i] + self.sphase[i])
            if tw < 0.35:
                continue
            d2 = (self.xx - self.sx[i]) ** 2 + (self.yy - self.sy[i]) ** 2
            g = (200.0 * tw) * np.exp(-d2 / (2.0 * 0.55 ** 2))
            out[..., 0] += g
            out[..., 1] += g
            out[..., 2] += g * 0.95
        return np.clip(out, 0.0, 255.0).astype(np.float32)


class AmbientWood(ProceduralAnimation):
    """Wood-grain rings - concentric grain distorted by noise. Warm, organic."""

    PALETTE = [(0.00, (40, 18, 6)), (0.45, (110, 55, 20)),
               (0.72, (170, 100, 45)), (0.92, (210, 150, 90))]

    def __init__(self, width, height, fps=30, speed=1.0, rings=5.0, seed=103,
                 palette=None, warp=1.0):
        super().__init__(width, height, fps)
        xn = np.linspace(-0.5, 0.5, width, dtype=np.float32)
        yn = np.linspace(-0.5, 0.5, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.r = np.sqrt(self.xn ** 2 + (self.yn * 1.6) ** 2)
        self.rings = rings
        self.speed = speed
        self.warp = warp
        self.noise = _ValueNoise3D(16, seed)
        self.lut = _build_palette_lut(_resolve_palette(palette, self.PALETTE))

    def generate_frame(self, time):
        t = float(time)
        z = t * 0.03 * self.speed
        n = _fbm(self.noise, (self.xn + 0.5) * 2.0, (self.yn + 0.5) * 2.0, z, 3)
        grain = (self.r * self.rings + (n - 0.5) * 1.2 * self.warp) % 1.0
        f = 0.5 + 0.5 * np.sin(2 * np.pi * grain)
        col = _map_lut(self.lut, f)
        col = _sat_boost(col, 1.15)
        return (col * (0.5 + 0.5 * f)[..., None]).astype(np.float32)


class SkyCycle(ProceduralAnimation):
    """Day -> sunset -> night -> storm -> dawn, ~150s loop.

    Design rules (per the user):
      - Sky is plain dark blue and just DARKENS through the cycle; it goes
        full BLACK at night. The sky never takes on sunset color.
      - The CLOUDS carry all the color: bright-white in day, warm sunset
        oranges/pinks at sunset, dim violet at dusk, dark gray at night,
        nearly black during the storm.
      - The moon is SMALL but bright, only visible at night.
      - Clouds get illuminated by moonlight when they're close to the moon
        and stay dark when far from it. So as a cloud drifts across the
        moon you watch its near-moon edges glow, then dim as it moves on.
        Clouds that cover the moon also occlude it (the cloud opacity
        blends over the moon disc).
      - Storm window: cloud coverage ramps up, clouds darken, deterministic
        lightning flashes punctuate the dark.
    """

    # Sky luminance per phase (dark blue is the norm; only darkens to black).
    # No warm color ever - all color lives on the clouds. Day holds for most
    # of the loop; sunset/dusk is a gradual fade; night + storm are short
    # tail events.
    SKY_KEYS = [
        (0.00, (12, 28, 75)),   # dark blue day (the norm)
        (0.50, (12, 28, 75)),   # hold blue through the long day
        (0.62, (9, 22, 60)),    # very gradual sky darkening
        (0.72, (3, 8, 25)),     # darker still
        (0.82, (0, 0, 0)),      # BLACK night
        (0.95, (0, 0, 0)),      # black through the storm
        (0.98, (6, 14, 38)),    # pre-dawn
        (1.00, (12, 28, 75)),   # back to blue
    ]

    def __init__(self, width, height, fps=30, duration=180.0, seed=7,
                 feather=0.20):
        super().__init__(width, height, fps)
        self.duration = float(duration)
        # Cloud-edge feather width (in noise-value units). Larger = softer,
        # more gradual cloud edges dissolving into the sky.
        self.feather = max(0.04, float(feather))
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.xx, self.yy = np.meshgrid(np.arange(width, dtype=np.float32),
                                       np.arange(height, dtype=np.float32))
        self.clouds = _ValueNoise3D(16, seed)
        self.cloud_scale = 2.2          # constant cloud feature scale
        # Small moon up and slightly left of center.
        self.moon_x = (width - 1) * 0.45
        self.moon_y = (height - 1) * 0.30
        # Moon size: smaller, still bright. Sigma ~0.35 LED -> the moon is
        # essentially a single bright pixel with a hint of glow.
        self.moon_sigma = max(0.32, min(width, height) * 0.035)
        # Moonlight reach: a touch wider, so the proximity gradient is clear.
        self.moon_reach = max(2.4, min(width, height) * 0.28)

    @staticmethod
    def _interp_color(keys, x):
        """Cyclic interp through (phase, rgb) keypoints."""
        for i in range(len(keys) - 1):
            p0, c0 = keys[i]
            p1, c1 = keys[i + 1]
            if p0 <= x <= p1:
                f = (x - p0) / max(1e-6, p1 - p0)
                return np.array(c0, np.float32) * (1 - f) + \
                       np.array(c1, np.float32) * f
        return np.array(keys[-1][1], np.float32)

    def _base_cloud_color(self, ph):
        """Cloud base color per phase. Cloud color is where the sunset lives.
        Day (white) holds the norm; sunset->night is a long gradual fade;
        night/storm base is essentially BLACK so the clouds become visible
        only via the moonlight proximity gradient.
        """
        day = np.array([240, 245, 255], np.float32)     # bright white day cloud
        sunset = np.array([255, 130, 75], np.float32)   # warm orange/pink sunset
        dusk = np.array([85, 50, 110], np.float32)      # dim violet
        night = np.array([2, 2, 5], np.float32)         # essentially black
        storm = np.array([3, 3, 6], np.float32)         # near-black storm
        if ph < 0.50:
            return day
        if ph < 0.62:
            f = (ph - 0.50) / 0.12          # long gradual sunset
            return day * (1 - f) + sunset * f
        if ph < 0.72:
            f = (ph - 0.62) / 0.10          # gradual sunset->dusk
            return sunset * (1 - f) + dusk * f
        if ph < 0.82:
            f = (ph - 0.72) / 0.10          # gradual dusk->near-black
            return dusk * (1 - f) + night * f
        if ph < 0.90:
            return night                     # held night (clouds invisible
                                             # except where moonlit)
        if ph < 0.94:
            f = (ph - 0.90) / 0.04
            return night * (1 - f) + storm * f
        if ph < 0.98:
            f = (ph - 0.94) / 0.04
            return storm * (1 - f) + day * f
        return day

    def generate_frame(self, time):
        t = float(time)
        ph = (t / self.duration) % 1.0

        # --- 1. Sky (uniform, no gradient; just darkens with phase) ---
        sky_rgb = self._interp_color(self.SKY_KEYS, ph)
        frame = np.broadcast_to(sky_rgb, (self.height, self.width, 3)).astype(np.float32).copy()

        # --- 2. Phase factors (gradual sunset/dusk, brief storm tail) ---
        moon_vis = float(np.clip((ph - 0.78) / 0.04, 0.0, 1.0)) * \
            float(np.clip((0.95 - ph) / 0.04, 0.0, 1.0))
        storm = float(np.clip((ph - 0.88) / 0.02, 0.0, 1.0)) * \
            float(np.clip((0.95 - ph) / 0.02, 0.0, 1.0))

        base = self._base_cloud_color(ph)
        if moon_vis > 0.01:
            d2_m = (self.xx - self.moon_x) ** 2 + (self.yy - self.moon_y) ** 2
        else:
            d2_m = None

        # --- 3. FAR cloud layer (behind the moon) -------------------------
        # Parallax depth (the tunnel trick applied to the sky): the far layer
        # has smaller features, drifts SLOWER, and is dimmer + more
        # transparent, so it reads as distant clouds. Coordinate offset +41
        # decorrelates it from the near layer.
        far_cf = _fbm(self.clouds, self.xn * 3.1 + t * 0.035 + 41.0,
                      self.yn * 2.8 + 41.0, t * 0.004, octaves=4)
        far_thr = 0.56
        far_op = np.clip((far_cf - far_thr) / (self.feather * 1.2), 0.0, 1.0) * 0.55
        # Anti-light halo: the cloud-edge band (just below the threshold)
        # darkens the sky around clouds, making them pop by contrast.
        far_halo = np.clip((far_cf - (far_thr - 0.12)) / 0.12, 0.0, 1.0) - \
            np.clip((far_cf - far_thr) / 0.04, 0.0, 1.0)
        far_halo = np.clip(far_halo, 0.0, 1.0)
        frame = frame * (1.0 - far_halo[..., None] * 0.18)

        far_col = base * 0.6   # distant clouds are dimmer (atmospheric depth)
        if moon_vis > 0.01:
            # Far clouds get only a faint, wide moon wash (they're behind it).
            ill_far = np.exp(-d2_m / (2.0 * (self.moon_reach * 1.4) ** 2)) * moon_vis
            far_col = far_col * (1.0 - 0.5 * ill_far[..., None]) + \
                np.array([180, 195, 230], np.float32) * (0.5 * ill_far[..., None])
        far_op3 = far_op[..., None]
        frame = frame * (1.0 - far_op3) + far_col * far_op3

        # --- 4. Moon (small, bright), between the two cloud layers --------
        if moon_vis > 0.01:
            disc = np.exp(-d2_m / (2.0 * self.moon_sigma ** 2))
            tiny_halo = np.exp(-d2_m / (2.0 * (self.moon_sigma * 2.0) ** 2)) * 0.25
            moon_lum = (disc + tiny_halo) * (255.0 * moon_vis)
            frame[..., 0] += moon_lum
            frame[..., 1] += moon_lum
            frame[..., 2] += moon_lum * 0.97

        # --- 5. NEAR cloud layer (in front of the moon) ------------------
        # Larger features, drifts FASTER, fully opaque/bright. These are the
        # clouds that pass in front of the moon: they occlude it and catch
        # its light by proximity.
        near_cf = _fbm(self.clouds, self.xn * self.cloud_scale + t * 0.075,
                       self.yn * 2.0, t * 0.006, octaves=4)
        cov = 0.52 - 0.10 * storm
        near_op = np.clip((near_cf - cov) / self.feather, 0.0, 1.0)
        # Anti-light halo on the near layer too. Stronger than the far layer
        # because near clouds need more local contrast against the sky.
        near_halo = np.clip((near_cf - (cov - 0.16)) / 0.16, 0.0, 1.0) - \
            np.clip((near_cf - cov) / 0.04, 0.0, 1.0)
        near_halo = np.clip(near_halo, 0.0, 1.0)
        frame = frame * (1.0 - near_halo[..., None] * 0.28)

        near_col = np.broadcast_to(
            base, (self.height, self.width, 3)).astype(np.float32).copy()

        # Storm definition: lighter cloud tops on the near layer.
        if storm > 0.02:
            defn = np.clip((near_cf - cov) / max(1e-3, 1.0 - cov), 0.0, 1.0)
            light = np.array([52, 56, 72], np.float32)
            near_col = near_col + (light - near_col) * \
                (defn[..., None] * storm * 0.75)

        # Moonlight proximity gradient on the near clouds.
        if moon_vis > 0.01:
            ill = np.exp(-d2_m / (2.0 * self.moon_reach ** 2)) * moon_vis
            moonlight = np.array([230, 238, 255], np.float32)
            m3 = ill[..., None]
            near_col = near_col * (1.0 - m3) + moonlight * m3

        near_op3 = near_op[..., None]
        frame = frame * (1.0 - near_op3) + near_col * near_op3

        return np.clip(frame, 0.0, 255.0).astype(np.float32)


class NebulaCycle(ProceduralAnimation):
    """Famous nebulae, 30s crossfading between each.

    Each renders a simplified version of a real Hubble photograph signature
    (palette + dominant structure) abstracted for a 10x10 + diffuser. Uses
    everything we've built:
      - float output (sigma-delta dithering)
      - coherent value noise for gas (not random)
      - anti-light contrast where it makes structure pop
      - feathered edges so gas dissolves into space (--param feather)
      - hard outer cutoff for genuinely black corners
      - layered structure (back gas + structure + bright core)

    Nebulae (5):
      orion     M42 - pink/magenta gas, bright cluster, cyan periphery
      helix     NGC 7293 - red outer ring, blue inner ring, white star
      pillars   M16 Eagle - vertical dark columns, tan gas, bright stars
      cats_eye  NGC 6543 - concentric red / yellow-green / blue shells
      crab      M1 - round red filaments around blue pulsar
    """

    NEBULAE = ['orion', 'helix', 'pillars', 'cats_eye', 'crab']

    def __init__(self, width, height, fps=30,
                 hold_seconds=60.0, crossfade_seconds=30.0,
                 feather=0.20, seed=42):
        super().__init__(width, height, fps)
        self.hold = float(hold_seconds)
        self.crossfade = float(crossfade_seconds)
        self.slot = self.hold + self.crossfade
        self.feather = max(0.04, float(feather))
        self._scale = float(min(width, height))
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.xx, self.yy = np.meshgrid(np.arange(width, dtype=np.float32),
                                       np.arange(height, dtype=np.float32))
        cx, cy = (width - 1) * 0.5, (height - 1) * 0.5
        self.cxp, self.cyp = cx, cy
        max_r = max(np.hypot(cx, cy), 1.0)
        self.r = (np.sqrt((self.xx - cx) ** 2 + (self.yy - cy) ** 2)
                  / max_r).astype(np.float32)
        self.noise_a = _ValueNoise3D(16, seed)

    @staticmethod
    def _smoothstep(u):
        u = max(0.0, min(1.0, float(u)))
        return u * u * (3.0 - 2.0 * u)

    def _gauss_xy(self, cx, cy, sigma):
        d2 = (self.xx - cx) ** 2 + (self.yy - cy) ** 2
        return np.exp(-d2 / (2.0 * sigma * sigma))

    # ---- ORION M42 ----
    def _render_orion(self, t):
        frame = np.zeros((self.height, self.width, 3), np.float32)
        z = t * 0.018
        wx = (_fbm(self.noise_a, self.xn * 2.2, self.yn * 2.2, z, 2) - 0.5) * 0.4
        wy = (_fbm(self.noise_a, self.xn * 2.2 + 7, self.yn * 2.2 + 7, z, 2) - 0.5) * 0.4
        n = _fbm(self.noise_a, self.xn * 2.0 + wx + z * 0.4,
                 self.yn * 1.8 + wy, z, octaves=3)
        bias = np.exp(-((self.xn - 0.40) ** 2 + (self.yn - 0.48) ** 2) / 0.20)
        gas_field = np.clip(n * bias * 1.4, 0.0, 1.0)
        magenta = np.array([180, 50, 130], np.float32)
        violet = np.array([90, 40, 160], np.float32)
        frame += magenta[None, None] * gas_field[..., None] * 0.85
        frame += violet[None, None] * (gas_field[..., None] ** 2) * 0.4
        cyan_ring = np.exp(-((self.r - 0.55) ** 2) / 0.08) * gas_field
        frame[..., 1] += cyan_ring * 60
        frame[..., 2] += cyan_ring * 90
        tcx = (self.width - 1) * 0.42
        tcy = (self.height - 1) * 0.48
        core_sigma = max(0.40, self._scale * 0.05)
        core = self._gauss_xy(tcx, tcy, core_sigma)
        pulse = 0.85 + 0.15 * np.sin(t * 0.22)
        core_col = np.array([255, 170, 200], np.float32)
        frame += core_col[None, None] * (core[..., None] * 220.0 * pulse / 255.0)
        d2c = (self.xx - tcx) ** 2 + (self.yy - tcy) ** 2
        halo = np.clip(np.exp(-d2c / (2 * (core_sigma * 2.5) ** 2)) - core, 0.0, 1.0)
        frame *= (1.0 - halo[..., None] * 0.30)
        outer = np.clip((0.85 - self.r) / self.feather, 0.0, 1.0)
        frame *= outer[..., None]
        return frame

    # ---- HELIX NGC 7293 ----
    def _render_helix(self, t):
        frame = np.zeros((self.height, self.width, 3), np.float32)
        z = t * 0.04
        n = _fbm(self.noise_a, self.xn * 2.4, self.yn * 2.4, z, 2)
        wob = 0.04 * (n - 0.5)
        red_ring = np.exp(-((self.r + wob - 0.55) ** 2) / 0.035)
        frame += np.array([210, 50, 90], np.float32)[None, None] * red_ring[..., None] * 0.95
        blue_ring = np.exp(-((self.r + wob - 0.30) ** 2) / 0.022)
        frame += np.array([40, 160, 210], np.float32)[None, None] * blue_ring[..., None] * 0.95
        d2c = (self.xx - self.cxp) ** 2 + (self.yy - self.cyp) ** 2
        star_sigma = max(0.32, self._scale * 0.035)
        star = np.exp(-d2c / (2.0 * star_sigma * star_sigma))
        frame += np.array([220, 235, 250], np.float32)[None, None] * star[..., None]
        frame *= (0.80 + 0.40 * n[..., None])
        outer = np.clip((0.78 - self.r) / self.feather, 0.0, 1.0)
        frame *= outer[..., None]
        return frame

    # ---- EAGLE M16 Pillars ----
    def _render_pillars(self, t):
        frame = np.zeros((self.height, self.width, 3), np.float32)
        z = t * 0.012
        n = _fbm(self.noise_a, self.xn * 2.0 + z * 0.3, self.yn * 2.0, z, octaves=3)
        gas = np.array([170, 80, 40], np.float32)
        teal = np.array([40, 150, 110], np.float32)
        top_haze = np.clip(1.0 - self.yn, 0.0, 1.0)
        frame += gas[None, None] * (
            (0.55 + 0.45 * n[..., None]) * (0.55 + 0.45 * top_haze[..., None]))
        frame += teal[None, None] * (top_haze[..., None] * n[..., None]) * 0.35
        pcol = 0.5 + 0.5 * np.sin(self.xn * 2.0 * np.pi * 1.4 + 0.3)
        pcol = pcol ** 4
        pmask = np.clip((self.yn - 0.25) / 0.10, 0.0, 1.0)
        pillar = pcol * pmask * 0.85
        frame *= (1.0 - pillar[..., None])
        for sx_frac, sy_frac, w in [(0.20, 0.15, 1.0),
                                     (0.55, 0.10, 0.7),
                                     (0.78, 0.22, 0.85)]:
            sx = (self.width - 1) * sx_frac
            sy = (self.height - 1) * sy_frac
            d2 = (self.xx - sx) ** 2 + (self.yy - sy) ** 2
            s = np.exp(-d2 / (2.0 * 0.42 ** 2)) * 200.0 * w
            frame[..., 0] += s
            frame[..., 1] += s * 0.95
            frame[..., 2] += s * 0.85
        return frame

    # ---- CAT'S EYE NGC 6543 ----
    def _render_cats_eye(self, t):
        frame = np.zeros((self.height, self.width, 3), np.float32)
        n = _fbm(self.noise_a, self.xn * 3.0, self.yn * 3.0, t * 0.02, 2)
        breathe = 0.85 + 0.15 * np.sin(t * 0.18)
        outer = np.exp(-((self.r - 0.62) ** 2) / 0.025)
        frame += np.array([210, 50, 50], np.float32)[None, None] * outer[..., None] * (0.95 * breathe)
        mid = np.exp(-((self.r - 0.40) ** 2) / 0.020)
        frame += np.array([200, 200, 60], np.float32)[None, None] * mid[..., None] * (0.85 * breathe)
        inner = np.exp(-((self.r - 0.22) ** 2) / 0.018)
        frame += np.array([60, 130, 220], np.float32)[None, None] * inner[..., None] * (1.0 * breathe)
        d2c = (self.xx - self.cxp) ** 2 + (self.yy - self.cyp) ** 2
        star = np.exp(-d2c / (2.0 * max(0.36, self._scale * 0.04) ** 2))
        frame += np.array([250, 235, 200], np.float32)[None, None] * star[..., None]
        frame *= (0.80 + 0.30 * n[..., None])
        cut = np.clip((0.82 - self.r) / self.feather, 0.0, 1.0)
        frame *= cut[..., None]
        return frame

    # ---- CRAB M1 ----
    def _render_crab(self, t):
        frame = np.zeros((self.height, self.width, 3), np.float32)
        z = t * 0.05
        n = _fbm(self.noise_a, self.xn * 3.2 + z, self.yn * 3.2, z, 4)
        ridge = 1.0 - np.abs(2.0 * n - 1.0)
        ridge = ridge ** 1.5
        radial = np.exp(-(self.r ** 2) / 0.30)
        red = np.array([220, 70, 50], np.float32)
        mag = np.array([180, 60, 110], np.float32)
        intensity = ridge * radial
        frame += red[None, None] * intensity[..., None] * 0.90
        frame += mag[None, None] * (intensity[..., None] ** 2) * 0.5
        d2c = (self.xx - self.cxp) ** 2 + (self.yy - self.cyp) ** 2
        inner_glow = np.exp(-d2c / (2.0 * (self._scale * 0.18) ** 2))
        bluewhite = np.array([130, 170, 230], np.float32)
        frame += bluewhite[None, None] * inner_glow[..., None] * 0.55
        pulsar = np.exp(-d2c / (2.0 * 0.40 ** 2))
        flicker = 0.85 + 0.15 * np.sin(t * 3.0)
        ps = np.array([245, 245, 230], np.float32)
        frame += ps[None, None] * pulsar[..., None] * (220.0 / 255.0 * flicker)
        cut = np.clip((0.85 - self.r) / self.feather, 0.0, 1.0)
        frame *= cut[..., None]
        return frame

    def _render_one(self, name, t):
        return getattr(self, f"_render_{name}")(t)

    def generate_frame(self, t):
        t = float(t)
        n_nebs = len(self.NEBULAE)
        idx = int(t // self.slot) % n_nebs
        t_in = t % self.slot
        cur = self.NEBULAE[idx]
        if t_in < self.hold:
            frame = self._render_one(cur, t)
        else:
            u = self._smoothstep((t_in - self.hold) / max(0.01, self.crossfade))
            nxt = self.NEBULAE[(idx + 1) % n_nebs]
            a = self._render_one(cur, t)
            b = self._render_one(nxt, t)
            frame = a * (1.0 - u) + b * u
        return np.clip(frame, 0.0, 255.0).astype(np.float32)


class Phyllotaxis(ProceduralAnimation):
    """The sunflower's algorithm, made visible.

    A seed is born at the center bud every spawn_period seconds, rotated
    exactly one GOLDEN ANGLE (360 * (1 - 1/phi) = 137.5077...) from the
    previous seed, and drifts outward with r proportional to sqrt(age)
    (Vogel's model - equal area swept per unit time, so density stays
    uniform and motion decelerates like a ripple).

    The rules an attentive mind can discover by watching:
      - the birth rhythm (the bud swells at each spawn - the heartbeat)
      - no seed ever aligns into spokes (the golden angle is the most
        irrational division of the circle - optimal packing, provably)
      - Fibonacci spiral arms emerge as a CONSEQUENCE, never drawn
      - every frame is a mathematically valid sunflower (Vogel spiral)
      - hue is a slow clock: seeds carry their birth color outward, so
        radius reads as age and the disc is a color-gradient timeline

    Session rules honored: born at center (nothing pops from nowhere),
    feathered death at the rim (corners stay black), deterministic (zero
    randomness), slow/organic, float output for sigma-delta dithering.
    """

    PHI = (1.0 + 5.0 ** 0.5) / 2.0
    GOLDEN_ANGLE = 2.0 * np.pi * (2.0 - PHI)   # 2*pi/phi^2 ~ 137.5077 deg

    PALETTE = [
        (0.00, (40, 10, 95)),     # deep violet
        (0.20, (165, 30, 150)),   # magenta
        (0.40, (235, 70, 60)),    # ember
        (0.60, (250, 180, 60)),   # gold
        (0.80, (40, 170, 160)),   # teal
    ]

    def __init__(self, width, height, fps=30, speed=1.0,
                 spawn_period=1.6, lifetime=48.0, hue_period=210.0,
                 sigma_frac=0.055, palette=None):
        super().__init__(width, height, fps)
        self.speed = float(speed)
        self.spawn = max(0.2, float(spawn_period))
        self.life = max(5.0, float(lifetime))
        self.hue_period = max(10.0, float(hue_period))
        self._scale = float(min(width, height))
        self.sigma = max(0.45, float(sigma_frac) * self._scale)
        self.xs = np.arange(width, dtype=np.float32)
        self.ys = np.arange(height, dtype=np.float32)
        self.xx, self.yy = np.meshgrid(self.xs, self.ys)
        self.cx = (width - 1) / 2.0
        self.cy = (height - 1) / 2.0
        # Seeds dissolve just inside the panel so corners stay black.
        self.rim = 0.5 * self._scale * 0.92
        self.lut = _build_palette_lut(_resolve_palette(palette, self.PALETTE))
        self.lut_n = self.lut.shape[0]

    def _hue_color(self, hue):
        return self.lut[int((hue % 1.0) * self.lut_n) % self.lut_n]

    @staticmethod
    def _phi(z):
        # tanh approximation of the standard normal CDF (max err ~3e-4).
        return 0.5 * (1.0 + np.tanh(0.7978845608 * (z + 0.044715 * z * z * z)))

    def _splat(self, px, py, sigma):
        """Pixel-INTEGRATED Gaussian splat (exact anti-aliasing).

        Each LED's value is the integral of the seed's Gaussian over that
        LED's square area (product of CDF differences - separable). Unlike
        point-sampling, total emitted light is CONSTANT no matter where the
        seed sits between LEDs, so sub-pixel motion becomes a perfectly
        smooth energy handoff between neighbors - no shimmer, no pulsing.
        This is the optimal rendering a coarse grid physically allows; the
        diffuser is the reconstruction filter.
        """
        inv = 1.0 / sigma
        h = 0.5 * inv
        zx = (self.xs - px) * inv
        zy = (self.ys - py) * inv
        wx = self._phi(zx + h) - self._phi(zx - h)
        wy = self._phi(zy + h) - self._phi(zy - h)
        # Normalize so a perfectly centered seed peaks at 1.0.
        p = float(self._phi(np.float32(h)) - self._phi(np.float32(-h)))
        return np.outer(wy, wx) / (p * p)

    def generate_frame(self, time):
        t = float(time) * self.speed
        frame = np.zeros((self.height, self.width, 3), np.float32)

        # Seeds alive now: born in the window (t - lifetime, t].
        n_hi = int(np.floor(t / self.spawn))
        n_lo = max(0, int(np.ceil((t - self.life) / self.spawn)))
        for n in range(n_lo, n_hi + 1):
            age = t - n * self.spawn
            if age < 0.0 or age >= self.life:
                continue
            u = age / self.life
            r = self.rim * np.sqrt(u)          # Vogel: r ~ sqrt(age)
            th = n * self.GOLDEN_ANGLE
            px = self.cx + r * np.cos(th)
            py = self.cy + r * np.sin(th)
            # Envelope: emerge from the bud, dissolve feathered at the rim,
            # slightly dimmer with radius (the tunnel vignette lesson).
            fade_in = min(1.0, u / 0.06)
            k = min(1.0, max(0.0, (u - 0.82) / 0.18))
            fade_out = 1.0 - (k * k * (3.0 - 2.0 * k))
            env = fade_in * fade_out * (1.0 - 0.30 * u)
            if env <= 0.003:
                continue
            col = self._hue_color((n * self.spawn) / self.hue_period)
            g = self._splat(px, py, self.sigma) * env
            frame += col[None, None] * g[..., None]

        # The bud: a compact center glow that swells at each birth (the
        # piece's heartbeat) and carries the hue of the seed being born -
        # the source announces what it is about to create.
        phase = (t % self.spawn) / self.spawn
        swell = 0.55 + 0.45 * np.exp(-phase * 4.0)
        bud_col = self._hue_color(t / self.hue_period)
        bud = self._splat(self.cx, self.cy, self.sigma * 1.4) * swell
        frame += bud_col[None, None] * bud[..., None]

        return np.clip(frame, 0.0, 255.0).astype(np.float32)


class SilentDisco(ProceduralAnimation):
    """Looks timed to music with no mic - because it plays a silent song.

    A deterministic composition clock (BPM -> beats -> 4-beat bars ->
    8-bar sections) drives visual 'instruments', each with the attack/
    exponential-decay envelope of a struck drum:

      kick    four-on-the-floor bloom, bottom-center; accented on beat 1
      pump    the background DUCKS on every kick and swells back
              (sidechain compression, the signature EDM visual)
      snare   white band flash on beats 2 and 4
      hats    tiny alternating corner ticks on the 8ths (16ths in B section)
      bass    purple standing wave in the bottom rows, wobbling per beat
      lead    a bright dot playing a quantized 8-note arpeggio - it STEPS
              between positions on the 8th-note grid (quantized motion is
              the strongest 'this is music' tell)
      fill    a 16th-note sweep across the panel on the last beat of every
              4th bar (the drum fill)
      crash   gold shimmer wash on beat 1 of every 8-bar phrase

    Sections alternate every 8 bars: A = sparser (kick on 1 and 3, 8th
    hats), B = full energy (four-on-floor, 16th hats, deeper pump, wobble).
    Everything is a pure function of time - deterministic, loopable,
    legible: an attentive mind can count the bars and predict the fill.
    """

    LEAD_NOTES = [0, 3, 7, 10, 12, 10, 7, 3]     # minor arpeggio, 8 steps

    GOLD = 2.39996322972865  # golden angle (rad): deterministic wander

    def __init__(self, width, height, fps=30, bpm=118.0, pump=0.55,
                 palette=None):
        super().__init__(width, height, fps)
        self.beat = 60.0 / max(40.0, float(bpm))
        self.pump = float(pump)
        self._scale = float(min(width, height))
        self.xx, self.yy = np.meshgrid(np.arange(width, dtype=np.float32),
                                       np.arange(height, dtype=np.float32))
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.cx = (width - 1) / 2.0
        self.cy = (height - 1) / 2.0
        self.bass_mask = np.clip((self.yy / (height - 1.0) - 0.72) / 0.28,
                                 0.0, 1.0)
        self.noise = _ValueNoise3D(16, 5)
        self.lut = _build_palette_lut(_resolve_palette(palette,
                                                       NAMED_PALETTES['cosmic']))
        self.lut_n = self.lut.shape[0]

    def _note_color(self, note):
        return self.lut[int(((note % 12) / 12.0) * self.lut_n) % self.lut_n]

    def _wander(self, k, r_frac=0.24):
        """Deterministic organic wander: hit k lands at a golden-angle orbit
        around center - never repeats, never leaves the panel."""
        ang = k * self.GOLD
        rad = self._scale * r_frac * (0.55 + 0.45 * np.sin(k * 0.7))
        return (self.cx + rad * np.cos(ang), self.cy + rad * np.sin(ang))

    def generate_frame(self, time):
        t = float(time)
        bt = t / self.beat                 # beats elapsed (float)
        beat_i = int(bt)
        bar_i = beat_i // 4
        bar_beat = beat_i % 4
        bar8 = bar_i % 8
        sec_b = ((bar_i // 8) % 2) == 1    # section B = full energy

        frame = np.zeros((self.height, self.width, 3), np.float32)

        # --- kick timing: every beat in B, beats 1 & 3 in A ---
        if sec_b:
            ks = bt % 1.0
            kick_idx = beat_i
        else:
            ks = bt % 2.0
            kick_idx = beat_i - (beat_i % 2)
        accent = 1.0 if (kick_idx % 4 == 0) else 0.78
        kick_env = float(np.exp(-ks * 4.5)) * accent

        # --- living background: drifting fBm field, sidechain-pumped ---
        depth = min(1.0, self.pump * (1.25 if sec_b else 1.0))
        bg_f = _fbm(self.noise, self.xn * 1.8 + t * 0.03,
                    self.yn * 1.8, t * 0.02, 3)
        bg_hue = (bg_f * 0.25 + t * 0.012) % 1.0
        fp = bg_hue * self.lut_n
        i0 = np.floor(fp).astype(np.int32) % self.lut_n
        bg_col = self.lut[i0]
        frame += bg_col * (0.20 * bg_f * (1.0 - depth * kick_env))[..., None]

        # --- kick: expanding RIPPLE from a wandering point ---
        kx, ky = self._wander(kick_idx, 0.20)
        r = np.sqrt((self.xx - kx) ** 2 + (self.yy - ky) ** 2)
        ring_r = ks * self._scale * 0.75            # expands as it decays
        ring = np.exp(-((r - ring_r) ** 2) / (2.0 * 1.1 ** 2))
        core = np.exp(-(r ** 2) / (2.0 * 1.0 ** 2)) * 0.6
        frame += np.array([255, 60, 20], np.float32)[None, None] * \
            ((ring + core) * kick_env * 0.9)[..., None]

        # --- snare: diagonal splash, angle rotates per hit, drifts in decay ---
        if bt >= 1.0:
            ss = (bt - 1.0) % 2.0
            snare_idx = int((bt - 1.0) // 2.0)
            snare_env = np.exp(-ss * 7.0)
            ang = snare_idx * self.GOLD + ss * 0.35   # slow sweep during decay
            sxc, syc = self._wander(snare_idx * 3 + 1, 0.14)
            d = np.abs((self.xx - sxc) * np.cos(ang)
                       + (self.yy - syc) * np.sin(ang))
            band = np.exp(-(d ** 2) / (2.0 * (0.09 * self._scale) ** 2))
            frame += np.array([240, 240, 255], np.float32)[None, None] * \
                (band * snare_env * 0.8)[..., None]

        # --- hats: ticks orbiting the panel rim (8ths in A, 16ths in B) ---
        sub = 4.0 if sec_b else 2.0
        hp = (bt * sub) % 1.0
        hat_idx = int(bt * sub)
        hat_env = np.exp(-hp * 9.0) * 0.5
        ha = hat_idx * self.GOLD * 1.6
        hx = self.cx + 0.42 * self._scale * np.cos(ha)
        hy = self.cy + 0.42 * self._scale * np.sin(ha)
        hat = np.exp(-(((self.xx - hx) ** 2) + ((self.yy - hy) ** 2))
                     / (2.0 * 0.5 ** 2))
        frame += np.array([180, 200, 255], np.float32)[None, None] * \
            (hat * hat_env)[..., None]

        # --- bass: two superposed waves + noise sway (organic undulation) ---
        wob_rate = 2.0 if sec_b else 1.0
        wob = (0.5 + 0.5 * np.sin(2.0 * np.pi *
                                  (self.xn * 1.2 - bt * wob_rate * 0.5))) * \
              (0.6 + 0.4 * np.sin(2.0 * np.pi *
                                  (self.xn * 0.5 + bt * 0.21)))
        frame += np.array([90, 20, 200], np.float32)[None, None] * \
            (self.bass_mask * wob * (0.30 + 0.25 * kick_env))[..., None]

        # --- lead: quantized arpeggio with a comet TRAIL; pattern varies
        #     per phrase (as-is / reversed / transposed) - deterministic ---
        phrase = bar_i // 8
        notes = list(self.LEAD_NOTES)
        if phrase % 4 == 1:
            notes = notes[::-1]
        elif phrase % 4 == 2:
            notes = [n + 3 for n in notes]
        elif phrase % 4 == 3:
            notes = [n + 5 for n in notes[::-1]]
        step_f = bt * 2.0
        lp = step_f % 1.0
        for ghost in range(3):                        # current + 2 ghosts
            s = int(step_f) - ghost
            if s < 0:
                continue
            note = notes[s % len(notes)] + (2 if sec_b else 0)
            lx = 1.0 + ((note % 12) / 12.0) * (self.width - 3.0)
            ly = (self.height - 1.0) * (0.42 - 0.22 * ((note % 12) / 12.0))
            genv = np.exp(-(lp + ghost) * 2.2)
            dot = np.exp(-(((self.xx - lx) ** 2) + ((self.yy - ly) ** 2))
                         / (2.0 * 0.55 ** 2))
            frame += self._note_color(note)[None, None] * \
                (dot * genv)[..., None]

        # --- drum fill: 16th sweep, direction alternates per fill ---
        if bar_beat == 3 and (bar8 == 3 or bar8 == 7):
            beat_ph = bt % 1.0
            idx16 = min(3, int(beat_ph * 4.0))
            if (bar_i // 4) % 2 == 1:
                idx16 = 3 - idx16                     # sweep back the other way
            fx = (self.width - 1.0) * (idx16 / 3.0)
            p16 = (beat_ph * 4.0) % 1.0
            fill_env = np.exp(-p16 * 6.0)
            fill = np.exp(-((self.xx - fx) ** 2) / (2.0 * 0.8 ** 2))
            frame += np.array([255, 160, 220], np.float32)[None, None] * \
                (fill * fill_env * 0.8)[..., None]

        # --- crash: expanding gold ring from center on each phrase ---
        cs = bt % 32.0
        if cs < 4.0:
            crash_env = np.exp(-cs * 1.1)
            rc = np.sqrt((self.xx - self.cx) ** 2 + (self.yy - self.cy) ** 2)
            cr = cs * self._scale * 0.35
            cring = np.exp(-((rc - cr) ** 2) / (2.0 * 1.6 ** 2))
            frame += np.array([255, 230, 150], np.float32)[None, None] * \
                (cring * crash_env * 0.6)[..., None]

        return np.clip(frame, 0.0, 255.0).astype(np.float32)


class PassingClouds(ProceduralAnimation):
    """Realistic daytime clouds drifting across a blue sky.

    The realism cues, each cheap but physical:
      - sky GRADIENT: deep zenith blue at the top fading to pale horizon
        blue at the bottom (instantly reads as 'sky')
      - three PARALLAX layers: high thin clouds (small, slow, translucent),
        mid, and low cumulus (big, fast, bright) - apparent speed increases
        as clouds get nearer, exactly like looking out a window
      - SELF-SHADOWING: each cloud is lit from above-left. Brightness is
        modulated by the density field's gradient, so cloud tops glow
        white (silver lining) while bellies shade gray-blue - this is what
        makes a blob read as a puffy 3D cloud
      - ANTI-LIGHT: the sky darkens slightly in a ring just outside each
        cloud, so white edges pop by contrast
      - WEATHER cycle: coverage slowly waxes and wanes (~3.5 min period),
        so the sky drifts between sparse and broken - skies never sit still
      - clouds drift as coherent UNITS (strong advection, near-zero boil)
    """

    # Uniform DEEP blue - no horizon gradient. The dark field is what makes
    # the white cumulus read as extreme.
    SKY = np.array([10, 24, 72], np.float32)
    # (layer scale, x-speed, coverage, max alpha, feather, light strength,
    #  base cloud color)
    LAYERS = [
        (3.0, 0.010, 0.63, 0.40, 0.22, 2.2, (200, 214, 238)),   # high, thin
        (2.2, 0.028, 0.59, 0.85, 0.15, 3.4, (238, 242, 252)),   # mid
        (1.5, 0.055, 0.55, 1.00, 0.11, 4.6, (252, 252, 254)),   # low cumulus
    ]

    def __init__(self, width, height, fps=30, speed=1.0, coverage=0.0,
                 weather_period=210.0, storm_trigger=0.030, seed=9):
        super().__init__(width, height, fps)
        self.speed = float(speed)
        self.coverage = float(coverage)     # +opens more cloud, -clears sky
        self.weather_period = max(20.0, float(weather_period))
        # Cloud-density level at which the sky "breaks" into a storm.
        # Raise it for rarer storms; set >1 to disable storms entirely.
        self.storm_trigger = float(storm_trigger)
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        self.noise = _ValueNoise3D(16, seed)
        # Flat deep-blue sky, no horizon.
        self.sky = np.broadcast_to(
            self.SKY, (height, width, 3)).astype(np.float32).copy()

    @staticmethod
    def _hash(k):
        """Deterministic irregular value in [0,1) from an index (no RNG)."""
        v = np.sin(float(k) * 12.9898) * 43758.5453
        return float(v - np.floor(v))

    @staticmethod
    def _sstep(u):
        u = min(1.0, max(0.0, float(u)))
        return u * u * (3.0 - 2.0 * u)

    def _density_and_storm(self, t):
        """Natural storm trigger: the slow weather driver (sine + coherent
        noise drift) IS the cloud density. When density crosses
        storm_trigger the sky breaks into a storm; the storm deepens while
        density stays high and clears as the sky naturally thins. No
        schedule - accumulation causes the storm.

        Returns (density_driver, S) where S is the storm envelope 0..1.
        """
        # Irregular slow drift sampled from the same coherent noise field.
        x = np.array([[t * 0.006 + 13.7]], np.float32)
        y = np.array([[4.2]], np.float32)
        z = np.array([[t * 0.0037]], np.float32)
        n1 = float(self.noise.sample(x, y, z)[0, 0])
        n2 = float(self.noise.sample(x * 2.3 + 31.0, y + 8.0, z * 1.7)[0, 0])
        drift = 0.65 * n1 + 0.35 * n2                  # 0..1, slow, irregular
        d = 0.06 * np.sin(2.0 * np.pi * t / self.weather_period) \
            + 0.11 * (drift - 0.5) + self.coverage
        S = self._sstep((d - self.storm_trigger) / 0.045)
        return d, S

    def generate_frame(self, time):
        t = float(time) * self.speed
        frame = self.sky.copy()

        # Natural storm trigger: when the slow density driver crosses the
        # trigger level, the sky breaks. S deepens with density and clears
        # as the sky thins - accumulation CAUSES the storm.
        d, S = self._density_and_storm(t)

        if S > 0.0:
            # Sky deepens toward dark slate as the storm builds.
            slate = np.array([14, 18, 30], np.float32)
            frame = frame * (1.0 - 0.75 * S) + slate[None, None] * (0.75 * S)
            # Bruise field: slow green-grey patches, deepest in dark masses.
            bf = _fbm(self.noise, self.xn * 1.3 + t * 0.008 + 77.0,
                      self.yn * 1.3 + 77.0, t * 0.003, 2)
            bruise = np.clip((bf - 0.46) / 0.18, 0.0, 1.0) * S

        # Coverage: slow weather density + storm self-intensification
        # (a breaking sky piles on more cloud).
        weather = d + 0.15 * S

        acc_a = None
        for li, (scale, vx, cov, amax, feather, lightk, col) in \
                enumerate(self.LAYERS):
            off = 31.0 * li
            cf = _fbm(self.noise,
                      self.xn * scale + t * vx + off,
                      self.yn * (scale * 0.9) + off,
                      t * 0.004,                    # near-zero boil
                      octaves=4)
            thr = cov - weather
            a = np.clip((cf - thr) / feather, 0.0, 1.0) * amax

            # Anti-light: darken sky in the band just below threshold so
            # bright cloud edges pop against slightly deeper blue.
            halo = np.clip((cf - (thr - 0.10)) / 0.10, 0.0, 1.0) - \
                np.clip((cf - thr) / 0.04, 0.0, 1.0)
            frame *= (1.0 - np.clip(halo, 0.0, 1.0)[..., None] * 0.12)

            # Self-shadowing: light from above(-left). The density field's
            # vertical gradient says which way each cloud surface faces -
            # top edges brighten (silver lining), bellies shade gray-blue.
            gy, gx = np.gradient(cf)
            lit = np.clip(1.0 + lightk * (gy * 3.0 + gx * 1.0), 0.42, 1.35)
            cloud = np.array(col, np.float32)[None, None] * lit[..., None]
            # Shadowed parts drift toward blue-gray (skylight fill).
            shadow = np.clip(1.0 - lit, 0.0, 0.45)[..., None]
            cloud = cloud * (1.0 - shadow) + \
                np.array([150, 162, 185], np.float32)[None, None] * shadow

            if S > 0.0:
                # THUNDERHEADS: don't flatten to grey - deepen the contrast.
                # Dense, shadowed pockets plunge toward dark storm grey
                # while the sunlit crowns STAY bright white and fluffy.
                depth = np.clip((cf - thr) * 2.4, 0.0, 1.0)
                dark_mix = np.clip(S * depth * np.clip(1.15 - lit, 0.0, 1.0),
                                   0.0, 0.85)[..., None]
                cloud = cloud * (1.0 - dark_mix) + \
                    np.array([50, 54, 66], np.float32)[None, None] * dark_mix
                # Crowns dim only slightly - the fluff survives the storm.
                cloud *= (1.0 - 0.10 * S)
                # Deep green bruises, sunk into the dark cloud masses.
                bm = (bruise * depth * 0.8)[..., None]
                cloud = cloud * (1.0 - bm) + \
                    np.array([38, 78, 46], np.float32)[None, None] * bm

            a3 = a[..., None]
            frame = frame * (1.0 - a3) + cloud * a3
            acc_a = a if acc_a is None else np.maximum(acc_a, a)

        # Lightning: dramatic MOVING bright-white flashes. While the storm
        # is at strength, hashed 4-second slots each may fire a strike whose
        # flash center CRAWLS across the sky (cloud-to-cloud), with a main
        # pulse, a flicker, and a dying afterglow.
        if S > 0.5:
            slot = int(t / 4.0)
            if self._hash(slot * 9.1 + 2.0) < 0.45:
                dt = t - slot * 4.0
                if dt < 0.9:
                    env = np.exp(-dt / 0.10)
                    if dt > 0.16:
                        env += 0.85 * np.exp(-(dt - 0.16) / 0.06)
                    if dt > 0.34:
                        env += 0.45 * np.exp(-(dt - 0.34) / 0.10)
                    # Start on one side, sweep INTO the panel so the crawl
                    # stays visible for the whole strike.
                    fx0 = (0.15 + 0.55 * self._hash(slot * 4.3 + 1.0)) * \
                        (self.width - 1)
                    direction = 1.0 if fx0 < (self.width - 1) * 0.5 else -1.0
                    travel = direction * (0.35 + 0.30 *
                                          self._hash(slot * 6.7 + 5.0)) * \
                        self.width
                    fx = fx0 + travel * (dt / 0.9)   # the flash MOVES
                    gw = np.exp(-((np.arange(self.width, dtype=np.float32)
                                   - fx) ** 2)
                                / (2.0 * (0.20 * self.width) ** 2))
                    lift = (0.30 + 0.70 * acc_a) * gw[None, :] * \
                        float(env) * S * 1.5
                    frame += np.array([255, 255, 255], np.float32)[None, None] * \
                        lift[..., None]
                    # Faint whole-sky sympathetic glow.
                    frame += np.array([200, 210, 255], np.float32)[None, None] * \
                        (float(env) * S * 0.10)

        return np.clip(frame, 0.0, 255.0).astype(np.float32)


class NightClouds(ProceduralAnimation):
    """Passing clouds at night: black sky, a small static moon, and clouds
    that exist only where its light finds them.

    The physical model:
      - The sky is BLACK. A moon (<= 4 lit pixels, placed by hash - a new
        seed moves it) is the only light source, with a tight halo and a
        faint airglow around it.
      - Clouds drift as coherent units (two parallax layers) but carry no
        light of their own: their brightness is the moonlight proximity
        field, so they fade in as they approach the moon and vanish into
        the dark as they leave.
      - DENSITY GATE: moonlight penetrates thin cloud but not dense cloud.
        The gate is GRADUAL (smoothstep on the density field), so a dense
        core near the moon reads as a dark silhouette wrapped in a bright
        silver rim - the core blocks the light, its thinning edges
        transmit it. Dense cloud crossing the moon occludes the disc
        itself (clouds composite over the moon).
    """

    MOONLIGHT = np.array([205, 218, 245], np.float32)   # cool moonlit cloud
    MOON = np.array([240, 244, 252], np.float32)
    AIRGLOW = np.array([70, 85, 130], np.float32)

    # (scale, x-speed, coverage, max alpha, feather, lit-scale)
    LAYERS = [
        (3.0, 0.012, 0.60, 0.60, 0.20, 0.55),   # far: small, slow, dim
        (1.7, 0.050, 0.54, 1.00, 0.13, 1.00),   # near: big, fast, bright
    ]

    def __init__(self, width, height, fps=30, speed=1.0, coverage=0.0,
                 moon_reach=0.26, density_gate=0.06, gate_feather=0.12,
                 corner=-1, inset=1, seed=11):
        super().__init__(width, height, fps)
        self.speed = float(speed)
        self.coverage = float(coverage)
        self.gate = float(density_gate)        # density offset where cloud
        self.gate_feather = max(0.03, float(gate_feather))  # goes opaque
        self._scale = float(min(width, height))
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        xx, yy = np.meshgrid(np.arange(width, dtype=np.float32),
                             np.arange(height, dtype=np.float32))
        self.noise = _ValueNoise3D(16, seed)

        # Moon: a HARD-EDGED 2x2 block (exactly 4 LEDs, no halo, no tails)
        # in a corner. corner: 0=TL 1=TR 2=BL 3=BR, -1 = pick from seed.
        # The hard stop matters beyond looks: a flat integer plateau has no
        # fractional pixels for the quantizer to toggle, so the moon can
        # never flicker.
        ci = int(corner)
        if ci < 0:
            ci = int(PassingClouds._hash(seed * 7.3 + 4.0) * 4) % 4
        ins = max(0, int(inset))
        mx = (ins + 0.5) if ci in (0, 2) else (width - 2 - ins) + 0.5
        my = (ins + 0.5) if ci in (0, 1) else (height - 2 - ins) + 0.5
        d2m = (xx - mx) ** 2 + (yy - my) ** 2
        # Hard disc: the 4 pixels around the half-integer center and nothing
        # else (their distance is ~0.71; the next ring is >=1.5).
        self.moon_mask = (np.sqrt(d2m) <= 0.9).astype(np.float32)
        reach = max(1.6, float(moon_reach) * self._scale)
        # Illumination field for the CLOUDS (invisible against black sky).
        self.ill = np.exp(-d2m / (2.0 * reach ** 2)).astype(np.float32)

    def generate_frame(self, time):
        t = float(time) * self.speed
        frame = np.zeros((self.height, self.width, 3), np.float32)

        # Black sky + the hard-edged moon. No airglow - crisp stop.
        frame += self.MOON[None, None] * self.moon_mask[..., None]

        for li, (scale, vx, cov, amax, feather, litscale) in \
                enumerate(self.LAYERS):
            off = 47.0 * li
            cf = _fbm(self.noise,
                      self.xn * scale + t * vx + off,
                      self.yn * (scale * 0.9) + off,
                      t * 0.004, octaves=4)
            thr = cov - self.coverage
            a = np.clip((cf - thr) / feather, 0.0, 1.0) * amax

            # Gradual density gate: thin cloud transmits moonlight,
            # dense cloud blocks it. trans falls smoothly 1 -> 0 as the
            # density field rises past the gate.
            u = np.clip((cf - (thr + self.gate)) / self.gate_feather,
                        0.0, 1.0)
            trans = 1.0 - u * u * (3.0 - 2.0 * u)

            # A cloud pixel's light = moonlight reaching it x what its
            # density lets through. Far from the moon: black (invisible).
            # HARD-CAPPED at 0.85 so no cloud, under any parameters, is
            # ever brighter than the moon - the source outshines the lit.
            lit = np.minimum(self.ill * trans * litscale, 0.85)[..., None]
            cloud_col = self.MOONLIGHT[None, None] * lit

            # Clouds composite OVER the sky/moon: a dense cloud crossing
            # the moon occludes the disc (dark silhouette, silver rim).
            a3 = a[..., None]
            frame = frame * (1.0 - a3) + cloud_col * a3

        return np.clip(frame, 0.0, 255.0).astype(np.float32)


class DayToNight(ProceduralAnimation):
    """One continuous sky: blue day -> golden hour -> dusk -> moonlit night.

    The same cloud field drifts through the entire arc - no scene cuts. What
    changes is the LIGHT, exactly as it does outdoors:

      day        sun high: clouds lit white from above, deep blue sky,
                 self-shadowed bellies (passing_clouds behaviour)
      golden     sun low: light warms and comes in at a shallow angle, so
                 the lighting gradient rotates from overhead to sideways
                 and cloud tops turn gold
      dusk       sun below the horizon: clouds are UNDERLIT crimson/magenta
                 while the sky deepens through violet - the sun is gone but
                 its light still reaches the cloud bases
      night      sun contributes nothing; the moon (hard 4-LED corner block)
                 fades up as the only source, and clouds become visible only
                 by proximity to it, with the density gate producing silver
                 rims and dark hearts (night_clouds behaviour)

    Sun and moon crossfade as light sources, so nothing pops - at any instant
    the frame is a physically coherent blend of the two.
    """

    # Sky colour keyframes across the cycle phase.
    SKY_KEYS = [
        (0.00, (10, 24, 72)),      # deep blue day
        (0.42, (16, 32, 82)),      # day holding
        (0.56, (46, 40, 86)),      # sun low, sky warming at depth
        (0.66, (34, 20, 54)),      # dusk violet
        (0.76, (8, 8, 24)),        # last light
        (0.84, (0, 0, 0)),         # night: black
        (0.96, (0, 0, 0)),         # night holding
        (1.00, (10, 24, 72)),      # dawn snap back to blue
    ]
    # Sunlight colour as the sun descends.
    SUN_KEYS = [
        (0.00, (252, 252, 254)),   # white midday
        (0.46, (255, 236, 200)),   # warming
        (0.56, (255, 176, 96)),    # golden hour
        (0.64, (238, 96, 84)),     # low crimson
        (0.72, (150, 44, 78)),     # last underlit magenta
        (0.80, (40, 14, 30)),      # gone
        (1.00, (252, 252, 254)),
    ]
    MOONLIGHT = np.array([205, 218, 245], np.float32)
    MOON = np.array([240, 244, 252], np.float32)

    # (scale, x-speed, coverage, max alpha, feather, light strength)
    LAYERS = [
        (3.0, 0.012, 0.62, 0.55, 0.20, 2.4),   # far
        (1.6, 0.052, 0.56, 1.00, 0.13, 4.2),   # near
    ]

    def __init__(self, width, height, fps=30, speed=1.0, coverage=0.0,
                 cycle_seconds=420.0, moon_reach=0.26, density_gate=0.06,
                 gate_feather=0.12, corner=-1, inset=1, seed=9):
        super().__init__(width, height, fps)
        self.speed = float(speed)
        self.coverage = float(coverage)
        self.cycle = max(30.0, float(cycle_seconds))
        self.gate = float(density_gate)
        self.gate_feather = max(0.03, float(gate_feather))
        self._scale = float(min(width, height))
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)
        xx, yy = np.meshgrid(np.arange(width, dtype=np.float32),
                             np.arange(height, dtype=np.float32))
        self.noise = _ValueNoise3D(16, seed)

        # Moon: hard 2x2 block in a corner (same as night_clouds).
        ci = int(corner)
        if ci < 0:
            ci = int(PassingClouds._hash(seed * 7.3 + 4.0) * 4) % 4
        ins = max(0, int(inset))
        mx = (ins + 0.5) if ci in (0, 2) else (width - 2 - ins) + 0.5
        my = (ins + 0.5) if ci in (0, 1) else (height - 2 - ins) + 0.5
        d2m = (xx - mx) ** 2 + (yy - my) ** 2
        self.moon_mask = (np.sqrt(d2m) <= 0.9).astype(np.float32)
        reach = max(1.6, float(moon_reach) * self._scale)
        self.ill = np.exp(-d2m / (2.0 * reach ** 2)).astype(np.float32)

    @staticmethod
    def _key(keys, ph):
        for i in range(len(keys) - 1):
            p0, c0 = keys[i]
            p1, c1 = keys[i + 1]
            if p0 <= ph <= p1:
                u = (ph - p0) / max(1e-6, p1 - p0)
                u = u * u * (3.0 - 2.0 * u)
                return (np.array(c0, np.float32) * (1 - u)
                        + np.array(c1, np.float32) * u)
        return np.array(keys[-1][1], np.float32)

    def generate_frame(self, time):
        t = float(time) * self.speed
        ph = (t / self.cycle) % 1.0

        # Light-source weights: the sun sets, the moon takes over, and the
        # sun ramps back up before the wrap so dawn is continuous (not a cut).
        sun = min(1.0, (1.0 - PassingClouds._sstep((ph - 0.50) / 0.28))
                  + PassingClouds._sstep((ph - 0.95) / 0.05))
        moon = PassingClouds._sstep((ph - 0.72) / 0.12) * \
            (1.0 - PassingClouds._sstep((ph - 0.97) / 0.03))
        sun_col = self._key(self.SUN_KEYS, ph)
        # Sun elevation drives the lighting DIRECTION: overhead at midday,
        # shallow/sideways at golden hour, from below at dusk.
        elev = (1.0 - 2.2 * PassingClouds._sstep((ph - 0.44) / 0.30)
                + 2.2 * PassingClouds._sstep((ph - 0.95) / 0.05))

        frame = np.broadcast_to(self._key(self.SKY_KEYS, ph),
                                (self.height, self.width, 3)).astype(np.float32).copy()
        frame += self.MOON[None, None] * (self.moon_mask * moon)[..., None]

        weather = 0.05 * np.sin(2.0 * np.pi * t / 210.0) + self.coverage

        for li, (scale, vx, cov, amax, feather, lightk) in \
                enumerate(self.LAYERS):
            off = 47.0 * li
            cf = _fbm(self.noise,
                      self.xn * scale + t * vx + off,
                      self.yn * (scale * 0.9) + off,
                      t * 0.004, octaves=4)
            thr = cov - weather
            a = np.clip((cf - thr) / feather, 0.0, 1.0) * amax

            # Anti-light halo (daytime only - needs a lit sky to bite).
            if sun > 0.02:
                halo = np.clip((cf - (thr - 0.10)) / 0.10, 0.0, 1.0) - \
                    np.clip((cf - thr) / 0.04, 0.0, 1.0)
                frame *= (1.0 - np.clip(halo, 0.0, 1.0)[..., None]
                          * 0.12 * sun)

            gy, gx = np.gradient(cf)
            # SUN component: the gradient term's sign follows elevation, so
            # as the sun sets the bright side migrates from cloud tops to
            # cloud bases (underlit dusk).
            lit_sun = np.clip(1.0 + lightk * (gy * 3.0 * elev + gx * 1.0),
                              0.30, 1.35)
            cloud_sun = sun_col[None, None] * lit_sun[..., None]
            shadow = np.clip(1.0 - lit_sun, 0.0, 0.45)[..., None]
            fill = np.array([150, 162, 185], np.float32) * \
                (0.35 + 0.65 * sun)
            cloud_sun = cloud_sun * (1.0 - shadow) + fill[None, None] * shadow

            # MOON component: proximity light through the density gate.
            u = np.clip((cf - (thr + self.gate)) / self.gate_feather, 0.0, 1.0)
            trans = 1.0 - u * u * (3.0 - 2.0 * u)
            lit_moon = np.minimum(self.ill * trans, 0.85)[..., None]
            cloud_moon = self.MOONLIGHT[None, None] * lit_moon

            cloud = cloud_sun * sun + cloud_moon * moon
            a3 = a[..., None]
            frame = frame * (1.0 - a3) + cloud * a3

        return np.clip(frame, 0.0, 255.0).astype(np.float32)


class LivingSky(ProceduralAnimation):
    """Passing clouds that live through the day. Most of the time: blue sky
    and fluffy white cumulus drifting by. Every so often one of two
    things happens, and then the ordinary sky comes back:

      evening   the light warms and sinks, the horizon glows, the clouds
                catch gold and then crimson from below, and the sky goes
                through violet to black; a moon comes out and lights the
                clouds that drift past it - thin cloud glows, the densest
                cloud hides the moon; then dawn: rose, peach, blue again
      storm     the clouds pile up and darken, the sky bruises plum and
                the clouds green-grey, lightning flashes inside the clouds
                and strikes down, and then it clears

    The order is clouds, evening, clouds, storm, and round again, starting
    in blue sky. In a playlist it carries on from where it left off the
    last time it was on, so the evening and the storm come round over the
    passes instead of never (resume=False starts afresh every time).

    Parameters (the player's --param name=value):
      speed      how fast the clouds drift (1 = normal, 2 = twice as fast)
      size       how big the clouds are (1 = normal, 2 = twice as big)
      sky        how light the daytime sky is: 0 = deep navy, 0.5 = normal,
                 1 = lightest (a lighter sky lights more of the panel, so
                 it draws more current)
      coverage   more cloud (+0.05) or less (-0.05)
      texture    how lumpy the clouds' shading is (0 = smooth, 1 = normal)
      calm       seconds of ordinary clouds before each event (600)
      night      seconds the evening, night and dawn take (240; 0 = never)
      storm      seconds a storm takes (100; 0 = never)
      lightning  brightness of the flashes (0 = none)
      bolts      share of the strikes that show a bolt (0 = flashes only)
      moon_x, moon_y   where the moon sits, as fractions of the panel
      moon_size  the moon's radius in pixels
      start      seconds into the cycle to begin at (calm = straight to
                 the evening, 2 * calm + night = straight to the storm)
      seed       which clouds: 0 = different ones every time the player
                 starts, any other number = the same ones every time

    Drawing the clouds is most of the work, and they move slowly, so they
    are not drawn afresh for every frame. The sky is drawn GLIDE seconds
    apart, a little ahead of time and a slice per frame, and the frames
    in between glide from one drawing to the next. That is within about 3
    levels of 255 of drawing every frame, for a fraction of the work, and
    the work is spread evenly. Only lightning is drawn live.

    How the clouds are made to look solid: each one shades what is behind
    it as seen from the sun (so by day the tops are white and the bellies
    blue-grey, and at sunset it is the bases that glow), and small lumps in
    the cloud catch the light on the side facing it. The noise layers are
    turned against each other, which keeps its grid from showing.
    """

    TRUE_COLOURS = True     # the player's --hue-shift leaves this one alone

    # The daytime sky and the colour of cloud in shadow against it, for
    # sky = 0, 0.25, 0.5, 0.75 and 1. One flat blue, no horizon by day.
    SKIES = [
        ((10, 24, 72), (84, 100, 142)),
        ((18, 52, 128), (96, 114, 158)),
        ((26, 78, 170), (106, 126, 172)),
        ((40, 104, 204), (116, 138, 186)),
        ((64, 136, 232), (128, 150, 198)),
    ]
    LIGHT = np.array([255, 255, 255], np.float32)     # sunlit cloud
    FAR = np.array([0.84, 0.88, 0.96], np.float32)    # far clouds: dimmer, bluer
    MOONLIGHT = np.array([205, 218, 245], np.float32)
    MOON = np.array([240, 244, 252], np.float32)
    STORM_SKY = np.array([12, 13, 32], np.float32)
    STORM_LIGHT = np.array([112, 116, 134], np.float32)
    STORM_SHADE = np.array([20, 22, 34], np.float32)
    PLUM = np.array([62, 26, 78], np.float32)         # bruise in sky and cloud
    GREEN = np.array([50, 78, 58], np.float32)        # bruise in the clouds

    # The evening: how far through, sky overhead, sky at the horizon, light
    # on the clouds, their shade, how much sun is left, and where it comes
    # from (1 = above, 0 = the side, below 0 = from under the clouds). It
    # starts and ends in the daytime colours; EDGES are the two rows next
    # to day (how far through, light on the clouds), whose sky and shade
    # are mixed from the day's and the neighbouring row's.
    EDGES = ((0.08, (255, 238, 204)), (0.92, (255, 236, 208)))
    EVENING = [
        (0.17, (30, 36, 92), (224, 124, 60), (255, 184, 104), (98, 76, 124), 1.0, 0.0),
        (0.25, (30, 18, 60), (196, 64, 52), (244, 102, 84), (66, 42, 92), 1.0, -1.0),
        (0.32, (8, 8, 26), (84, 24, 44), (156, 46, 80), (28, 18, 48), 0.8, -1.0),
        (0.38, (0, 0, 0), (0, 0, 0), (40, 14, 30), (6, 4, 12), 0.0, -1.0),
        (0.62, (0, 0, 0), (0, 0, 0), (40, 20, 40), (6, 4, 12), 0.0, -1.0),
        (0.68, (8, 8, 30), (96, 36, 60), (150, 62, 96), (26, 20, 50), 0.8, -1.0),
        (0.75, (30, 24, 70), (216, 96, 92), (246, 120, 122), (64, 46, 94), 1.0, -1.0),
        (0.83, (30, 40, 96), (236, 160, 104), (255, 190, 136), (96, 84, 130), 1.0, 0.0),
    ]

    # (scale, drift, coverage, max alpha, feather, light strength, octaves,
    #  the octave that makes the lumps, the two shadow steps as (down,
    #  across) pixels on a 64-pixel panel, moonlight strength)
    LAYERS = [
        (3.0, 0.012, 0.62, 0.80, 0.20, 3.0, 3, 1, ((1, 1), (3, 1)), 0.55),
        (1.6, 0.052, 0.56, 1.00, 0.13, 4.2, 4, 2, ((2, 1), (5, 2)), 1.00),
    ]
    TURN = (0.0, 0.65, 1.35, 2.2)   # each noise octave turned by this (rad)
    NIGHT_COVER = 0.06              # extra cloud while the moon is out

    GLIDE = 1.0 / 6.0               # seconds between drawings of the sky

    _left_off = None        # where the cycle had got to, for the next time
    _clouds_from = None     # where in the weather this run of the player began

    def __init__(self, width, height, fps=30, speed=1.0, size=1.0, sky=0.5,
                 coverage=0.0, texture=1.0, calm=600.0, night=240.0,
                 storm=100.0, lightning=1.0, bolts=0.5, moon_x=0.70,
                 moon_y=0.25, moon_size=3.2, moon_reach=0.30, start=0.0,
                 resume=True, seed=0):
        super().__init__(width, height, fps)
        self.speed = float(speed)
        self.size = max(0.2, float(size))
        at = min(1.0, max(0.0, float(sky))) * (len(self.SKIES) - 1)
        i = min(len(self.SKIES) - 2, int(at))
        both = np.array(self.SKIES[i:i + 2], np.float32)       # (2, 2, 3)
        self._sky, self._shade = both[0] + (both[1] - both[0]) * np.float32(at - i)
        self.coverage = float(coverage)
        self.texture = float(texture)
        self.calm = max(10.0, float(calm))
        self.night = max(0.0, float(night))
        self.storm = max(0.0, float(storm))
        self.lightning = max(0.0, float(lightning))
        self.bolts = float(bolts)
        self.cycle = 2.0 * self.calm + self.night + self.storm
        carried = LivingSky._left_off if resume else None
        self._t0 = float(start) if carried is None else carried
        # Different clouds each time: the same noise, joined at a random
        # moment of its (endless) drift, so they are as many and as big.
        self.noise = _ValueNoise3D(16, int(seed) or 9)
        if LivingSky._clouds_from is None:
            LivingSky._clouds_from = float(np.random.default_rng().uniform(0.0, 1e6))
        self._from = 0.0 if int(seed) else LivingSky._clouds_from
        # Faster clouds need drawing more often; past about one drawing a
        # frame there is nothing left to glide between.
        self._gap = self.GLIDE / max(1.0, abs(self.speed))
        self._live = self._gap * self.fps < 1.5
        self._at = None         # which gap the two drawings in hand span
        # _paint pauses once per octave, once per layer, and twice more.
        self._slices = 2 + sum(1 + layer[6] for layer in self.LAYERS)
        xn = np.linspace(0.0, 1.0, width, dtype=np.float32)
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)
        self.xn, self.yn = np.meshgrid(xn, yn)

        # Each octave of each layer on its own turned grid, worked out once.
        self._grids = []
        for li, layer in enumerate(self.LAYERS):
            scale = layer[0] / self.size
            u = self.xn * scale
            v = self.yn * (scale * 0.9)
            grids = []
            for k in range(layer[6]):
                f = 2.0 ** k
                c, s = math.cos(self.TURN[k]), math.sin(self.TURN[k])
                off = 47.0 * li
                grids.append((((u * c - v * s) * f + (off + 3.7 * k)),
                              ((u * s + v * c) * f + (off + 9.1 * k)),
                              c * f, s * f, f))
            self._grids.append(grids)

        day = np.concatenate([self._sky, self._sky, self.LIGHT, self._shade,
                              np.array([1.0, 1.0], np.float32)])
        table = [np.array(list(k[1]) + list(k[2]) + list(k[3]) + list(k[4])
                          + [k[5], k[6]], np.float32) for k in self.EVENING]
        edges = []
        for (_, light), near in zip(self.EDGES, (table[0], table[-1])):
            e = day.copy()
            e[0:3] += (near[0:3] - day[0:3]) * 0.5        # sky overhead
            e[3:6] += (near[3:6] - day[3:6]) * 0.25       # sky at the horizon
            e[6:9] = light
            e[9:12] += (near[9:12] - day[9:12]) * 0.35    # cloud shade
            e[13] = 0.7
            edges.append(e)
        self._ku = [0.0, self.EDGES[0][0]] + [k[0] for k in self.EVENING] \
            + [self.EDGES[1][0], 1.0]
        self._kv = np.array([day, edges[0]] + table + [edges[1], day], np.float32)
        rows = np.arange(height, dtype=np.float32)
        self._rows = rows
        self._cols = np.arange(width, dtype=np.float32)
        self._glow = (rows / max(1.0, height - 1.0)) ** 1.6   # horizon glow

        # The moon: a small hard-edged disc. Every pixel of it has the same
        # value, so there is no soft rim for the rounding to flicker on.
        xx, yy = np.meshgrid(self._cols, rows)
        mx = round(float(moon_x) * (width - 1))
        my = round(float(moon_y) * (height - 1))
        d2 = (xx - mx) ** 2 + (yy - my) ** 2
        self._moon_px = np.nonzero(d2 <= float(moon_size) ** 2)
        reach = max(1.6, float(moon_reach) * float(min(width, height)))
        self._moonlit = np.exp(-d2 / (2.0 * reach ** 2)).astype(np.float32)
        self._bolt = (None, None)

    def _where(self, p):
        """How far through the evening (0..1) and through the storm (0..1)
        the cycle is at `p` seconds; None for whichever is not on."""
        q = p % self.cycle
        if q < self.calm:
            return None, None
        q -= self.calm
        if q < self.night:
            return q / self.night, None
        q -= self.night
        if q < self.calm:
            return None, None
        return None, (q - self.calm) / self.storm

    def _light(self, u):
        """The row of the evening table for `u`, blended between rows."""
        ku = self._ku
        i = 0
        while i < len(ku) - 2 and u > ku[i + 1]:
            i += 1
        e = np.float32(min(1.0, max(0.0, (u - ku[i]) / (ku[i + 1] - ku[i]))))
        return self._kv[i] * (np.float32(1.0) - e) + self._kv[i + 1] * e

    def _field(self, li, p):
        """One cloud layer: its density, and the lumps in it alone. A
        generator: it pauses after each octave (see _paint)."""
        layer = self.LAYERS[li]
        p += self._from
        d = p * layer[1] * self.speed       # how far this layer has drifted
        z = p * 0.004                       # the clouds change shape slowly
        first_lump = layer[7]
        amp, norm = 1.0, 0.0
        total = lumps = None
        for k, (gx, gy, cf, sf, f) in enumerate(self._grids[li]):
            # The noise repeats every 16 units, so only the remainder of
            # the drift is added: same picture, and nothing loses precision
            # however long it has been running.
            n = self.noise.sample(gx + np.float32((cf * d) % 16.0),
                                  gy + np.float32((sf * d) % 16.0), z * f)
            if k:
                n *= amp
            total = n if total is None else total + n
            if k == first_lump:
                lumps = n
            norm += amp
            amp *= 0.5
            yield
        total *= 1.0 / norm
        return total, lumps, 1.0 / norm

    @staticmethod
    def _slope(f, ky, kx):
        """ky * (change down the picture) + kx * (change across it)."""
        g = np.zeros_like(f)
        if f.shape[0] > 1:
            g[1:-1] = f[2:]
            g[1:-1] -= f[:-2]
            g[1:-1] *= 0.5 * ky
            g[0] = (f[1] - f[0]) * ky
            g[-1] = (f[-1] - f[-2]) * ky
        if f.shape[1] > 1:
            g[:, 1:-1] += (f[:, 2:] - f[:, :-2]) * (0.5 * kx)
            g[:, 0] += (f[:, 1] - f[:, 0]) * kx
            g[:, -1] += (f[:, -1] - f[:, -2]) * kx
        return g

    @staticmethod
    def _cast(th, dy, dx):
        """out[y, x] = th[y - dy, x - dx], edges held: the cloud standing
        between each pixel and a light `dy` up and `dx` to the left."""
        h, w = th.shape
        out = np.empty_like(th)
        if dy >= 0:
            out[dy:, dx:] = th[:h - dy, :w - dx]
            if dy:
                out[:dy, dx:] = th[:1, :w - dx]
        else:
            out[:h + dy, dx:] = th[-dy:, :w - dx]
            out[h + dy:, dx:] = th[-1:, :w - dx]
        if dx:
            out[:, :dx] = out[:, dx:dx + 1]
        return out

    def generate_frame(self, time):
        p = self._t0 + float(time)
        LivingSky._left_off = p
        if self._live:
            frame, cover = self._draw(self._paint(p))
        else:
            i = math.floor(p / self._gap)
            f = p / self._gap - i
            if i != self._at:
                if self._at is not None and i == self._at + 1:
                    self._a = self._b
                    self._b = self._made or self._draw(self._ahead)
                else:                       # the first frame, or a jump
                    self._a = self._draw(self._paint(i * self._gap))
                    self._b = self._draw(self._paint((i + 1) * self._gap))
                self._diff = self._b[0] - self._a[0]
                self._at = i
                self._ahead = self._paint((i + 2) * self._gap)
                self._made, self._done = None, 0
            # This frame's slice of the drawing after next, so that it is
            # done by the time it is wanted.
            due = (f + 1.0 / (self._gap * self.fps)) * self._slices
            while self._made is None and self._done < due:
                self._made = next(self._ahead)
                self._done += 1
            frame = self._diff * np.float32(f)
            frame += self._a[0]
            cover = self._a[1]
        if cover is not None and self.lightning > 0.0:
            v = self._where(p)[1]
            if v is not None:
                S = self._storminess(v)
                if self._flash(frame.transpose(2, 0, 1), cover, p, S):
                    np.clip(frame, 0.0, 255.0, out=frame)
        return frame

    @staticmethod
    def _storminess(v):
        """How much of a storm it is (0..1), `v` of the way through it."""
        sstep = PassingClouds._sstep
        return sstep(v / 0.22) * (1.0 - sstep((v - 0.78) / 0.22))

    def _draw(self, painting):
        """Carry a painting through to its end and return what it made."""
        return next(made for made in painting if made is not None)

    def _paint(self, p):
        """The sky at `p` seconds, without lightning: a generator that
        pauses (yields None) after each slice of the work and at the end
        yields the picture and how much cloud covers each pixel (the
        latter only in a storm, for the lightning)."""
        u, v = self._where(p)
        sstep = PassingClouds._sstep
        h, w = self.height, self.width
        top = hor = self._sky
        hi, lo = self.LIGHT, self._shade
        sun, elev, moon, S = 1.0, 1.0, 0.0, 0.0
        if u is not None:
            k = self._light(u)
            top, hor, hi, lo = k[0:3], k[3:6], k[6:9], k[9:12]
            sun, elev = float(k[12]), float(k[13])
            moon = sstep((u - 0.33) / 0.09) * (1.0 - sstep((u - 0.58) / 0.10))
        elif v is not None:
            S = self._storminess(v)
            s32 = np.float32(S)
            top = hor = top + (self.STORM_SKY - top) * s32
            hi = hi + (self.STORM_LIGHT - hi) * s32
            lo = lo + (self.STORM_SHADE - lo) * s32

        frame = np.empty((3, h, w), np.float32)
        if hor is top:
            frame[:] = top[:, None, None]
        else:
            frame[:] = (top[:, None] + (hor - top)[:, None]
                        * self._glow[None, :])[:, :, None]
        plum = green = None
        if S > 0.0:
            # Bruises: slow patches, plum where the field is high (sky and
            # cloud), green-grey where it is low (cloud only).
            bf = _fbm(self.noise,
                      self.xn * 1.5 + np.float32((p * 0.010) % 16.0 + 77.0),
                      self.yn * 1.5 + 77.0, p * 0.003, 2)
            plum = np.clip((bf - 0.50) * (S / 0.16), 0.0, S)
            green = np.clip((0.47 - bf) * (S / 0.16), 0.0, S)
            frame += (self.PLUM - top)[:, None, None] * (plum * 0.8)[None]
        yield

        # Cover comes and goes slowly. A night keeps some cloud about for
        # the moon to light; a storm piles more on.
        weather = 0.03 * math.sin(2.0 * math.pi * p / 210.0) * (1.0 - 0.9 * moon) \
            + self.NIGHT_COVER * moon + 0.12 * S + self.coverage
        side = 1.0 - min(1.0, abs(elev))            # sun low: light from the side
        shade_k = 0.34 * min(1.0, abs(elev))
        below = elev < 0.0
        mp = self._moon_px
        through = None
        cover = None
        for li, (scale, drift, cov, amax, feather, lightk, octaves,
                 first_lump, steps, moonk) in enumerate(self.LAYERS):
            cf, lumps, unit = yield from self._field(li, p)
            thr = cov - weather
            a = np.clip((cf - thr) * (2.0 / feather), 0.0, 1.0)
            a = a * a * (3.0 - 2.0 * a)
            if amax != 1.0:
                a *= amax

            # Light: lumps facing the sun are bright...
            lf = cf if (lumps is None or not self.texture) \
                else cf + lumps * (1.5 * self.texture * unit)
            ky = lightk * 1.6 * max(-1.0, min(1.0, elev)) * self.size * h / 64.0
            kx = lightk * (0.6 + 0.8 * side) * self.size * w / 64.0
            lit = self._slope(lf, ky, kx)
            lit += 0.94
            # ...and cloud behind other cloud, as the sun sees it, is shaded.
            if shade_k > 0.0:
                th = np.clip((cf - thr) * (1.0 / (feather * 2.2)), 0.0, 1.0)
                g = self.size * h / 64.0
                for dy, dx in steps:
                    dy = min(h // 2, max(1, round(dy * g)))
                    dx = min(w // 2, max(1, round(dx * g)))
                    sh = self._cast(th, -dy if below else dy, dx)
                    sh *= shade_k
                    lit -= sh
            np.clip(lit, 0.0, 1.0, out=lit)
            hi_l, lo_l = hi * np.float32(sun), lo * np.float32(sun)
            if li == 0:
                hi_l, lo_l = hi_l * self.FAR, lo_l * self.FAR
            cloud = (hi_l - lo_l)[:, None, None] * lit[None]
            cloud += lo_l[:, None, None]

            if S > 0.0:
                cloud += (self.GREEN[:, None, None] - cloud) * (green * 0.55)[None]
                cloud += (self.PLUM[:, None, None] - cloud) * (plum * 0.25)[None]

            if moon > 0.0:
                # Moonlight gets through thin cloud better than through
                # dense cloud: near the moon a cloud has a silver rim and a
                # dimmer heart. `through` is how much of the moon's own
                # disc the clouds in front of it let past: thin cloud veils
                # it, the densest hides it.
                t_ = np.clip((cf - (thr + 0.04)) * (1.0 / 0.20), 0.0, 1.0)
                trans = 1.0 - t_ * t_ * (3.0 - 2.0 * t_) * 0.72
                trans *= self._moonlit
                np.minimum(trans, 0.85 / moonk, out=trans)
                trans *= moonk * moon
                cloud += self.MOONLIGHT[:, None, None] * trans[None]
                d_ = np.clip((cf[mp] - thr) * (1.0 / 0.16), 0.0, 1.0)
                d_ = 1.0 - d_ * d_ * (3.0 - 2.0 * d_) * amax
                through = d_ if through is None else through * d_

            cloud -= frame
            cloud *= a[None]
            frame += cloud
            if S > 0.5:
                cover = a if cover is None else np.maximum(cover, a)
            yield

        if moon > 0.0:
            frame[:, mp[0], mp[1]] += self.MOON[:, None] * (through * np.float32(moon))[None]
        np.clip(frame, 0.0, 255.0, out=frame)
        yield np.ascontiguousarray(frame.transpose(1, 2, 0)), cover

    def _flash(self, frame, cover, p, S):
        """Lightning. Every 4 seconds of storm may hold one strike: a glow
        inside the clouds that crawls sideways, sometimes with a bolt down
        from it, struck twice a quarter of a second apart and then gone.
        Strikes start at least 1.4 s apart, so there are never more than
        two flashes in any one second. Says whether it drew anything."""
        hsh = PassingClouds._hash
        slot = int(p / 4.0)
        if hsh(slot * 9.1 + 2.0) >= 0.55:
            return False
        dt = p - (slot * 4.0 + 2.6 * hsh(slot * 3.3 + 7.0))
        if not 0.0 <= dt < 0.9:
            return False
        again = dt - 0.24
        glow = math.exp(-dt / 0.10)
        bolt = math.exp(-dt / 0.05)
        if again > 0.0:
            glow += 0.6 * math.exp(-again / 0.12)
            bolt += 0.8 * math.exp(-again / 0.05)
        power = S * self.lightning
        wd, ht = self.width, self.height
        x0 = (0.15 + 0.55 * hsh(slot * 4.3 + 1.0)) * (wd - 1)
        way = 1.0 if x0 < (wd - 1) * 0.5 else -1.0
        fx = x0 + way * (0.35 + 0.30 * hsh(slot * 6.7 + 5.0)) * wd * (dt / 0.9)
        fy = (0.12 + 0.40 * hsh(slot * 2.9 + 3.0)) * (ht - 1)
        gx = np.exp(-((self._cols - fx) ** 2) / (2.0 * (0.17 * wd) ** 2))
        gy = np.exp(-((self._rows - fy) ** 2) / (2.0 * (0.20 * ht) ** 2))
        lift = cover * 0.75
        lift += 0.25
        lift *= gy[:, None] * (gx * np.float32(255.0 * 1.1 * glow * power))[None, :]
        frame += lift[None]
        # The whole sky answers faintly.
        frame += (np.array([200, 210, 255], np.float32)
                  * np.float32(0.10 * glow * power))[:, None, None]

        if bolt * power > 0.04 and hsh(slot * 5.7 + 11.0) < self.bolts:
            if self._bolt[0] != slot:
                # A jagged path from the glow down to the bottom edge, the
                # same for the whole strike.
                rng = np.random.default_rng(slot)
                ys = np.arange(int(fy), ht)
                lean = rng.choice((-0.35, 0.0, 0.35))
                xs = x0 + np.cumsum(rng.uniform(-1.3, 1.3, ys.size) + lean)
                xs = np.clip(np.round(xs), 0, wd - 1).astype(np.intp)
                self._bolt = (slot, (ys, xs))
            ys, xs = self._bolt[1]
            b = np.float32(255.0 * min(1.0, bolt * power))
            frame[:, ys, xs] += b
            frame[:, ys, np.maximum(xs - 1, 0)] += b * np.float32(0.30)
            frame[:, ys, np.minimum(xs + 1, wd - 1)] += b * np.float32(0.30)
        return True


# --- Drops, ripples and stars ----------------------------------------------
# Point-like animations: sparse events on mostly dark space. Sizes and speeds
# are in PIXELS (scaled to a 64-pixel-wide reference), not fractions of the
# frame, so a 64x8 --no-e strip and a full 64x64 panel show the same drop
# sizes; event rates scale with area so density per pixel matches too.

def _knee(col, knee=170.0):
    """Hue-preserving soft highlight compression for additive light: pixels
    whose brightest channel exceeds `knee` are scaled down as a whole, so
    overlapping drops get brighter without clipping to white or shifting
    hue. Anything below the knee is untouched (dark space stays dark)."""
    m = col.max(axis=-1, keepdims=True)
    if not (m > knee).any():            # nothing that bright: nothing to do
        return col
    over = np.maximum(m - knee, 0.0)
    target = knee + (255.0 - knee) * (1.0 - np.exp(-over / (255.0 - knee)))
    scale = np.where(m > knee, target / np.maximum(m, 1e-6), 1.0)
    return col * scale


def _hsv(h, s, v):
    """Vectorised HSV -> RGB (0..1 in, 0..1 out); h may be any real."""
    h = np.asarray(h, dtype=np.float32) % 1.0
    i = np.floor(h * 6.0)
    f = h * 6.0 - i
    p = v * (1 - s); q = v * (1 - s * f); t_ = v * (1 - s * (1 - f))
    i = i.astype(np.int32) % 6
    r = np.choose(i, [v, q, p, p, t_, v])
    g = np.choose(i, [t_, v, v, q, p, p])
    b = np.choose(i, [p, p, t_, v, v, q])
    return np.stack([r, g, b], axis=-1).astype(np.float32)


class _DropEngine:
    """Pool of falling drops that land and spread as expanding rings.

    Each drop: an optional fall (a soft streak sliding along `fall_dir`),
    an impact flash, then one or two rings expanding at `speed` px/s and
    fading over `life` s. Ring profile is a Gaussian in (distance - radius),
    so rings are anti-aliased at any sub-pixel position.

    Each drop is drawn only in the small square it can light. Everything a
    drop draws is a narrow Gaussian, so outside that square it is under a
    thousandth of one brightness level. Drawing every drop across the whole
    panel gave the same picture but cost a Pi 3 about 100 ms a frame with
    60 drops, three times the 33 ms a frame has at 30 fps."""

    # How far a ring, flash or streak reaches, in Gaussian widths. Past
    # this it is below 1e-6 of its peak and is not drawn.
    CUT = 3.8
    # A falling streak's tail is drawn this many pixels behind its head
    # (it fades as exp(-distance / 2.2), so this is also about 1e-5).
    TAIL = 26.0
    # Half-sizes of the squares drops are drawn in. A ring that needs more
    # than the last one is drawn over the whole panel.
    SIZES = (4, 6, 8, 10, 12, 14, 17, 20, 24, 28)
    # exp() of anything below this is taken as exp(-FLOOR), about 1e-13.
    # Without it the corners of a square give numbers so small that the
    # processor handles them on a slow path (denormals).
    FLOOR = 30.0

    def __init__(self, width, height, cap, rng):
        self.w, self.h, self.cap, self.rng = width, height, cap, rng
        ys, xs = np.mgrid[0:height, 0:width].astype(np.float32)
        self.xx, self.yy = xs, ys
        self._px = np.arange(width, dtype=np.float32)
        self._py = np.arange(height, dtype=np.float32)
        self._offsets = {k: np.arange(-k, k + 1, dtype=np.float32)
                         for k in self.SIZES}
        self._sizes = np.array(self.SIZES, np.float32)
        self._ksize = np.array(self.SIZES + (0,), np.int64)
        self._classes = np.arange(len(self.SIZES) + 2)
        # The drops are added up here, one plane per colour (planes are
        # several times quicker to fill than interleaved r,g,b pixels).
        self._acc = np.zeros((3, height, width), np.float32)
        self.x = np.zeros(cap, np.float32); self.y = np.zeros(cap, np.float32)
        self.t_imp = np.full(cap, -1e9, np.float32)
        self.col = np.zeros((cap, 3), np.float32)
        self.amp = np.zeros(cap, np.float32)
        self.speed = np.ones(cap, np.float32)
        self.life = np.ones(cap, np.float32)
        self.width = np.ones(cap, np.float32)
        self.fall = np.zeros(cap, np.float32)      # fall duration (s)
        self.fdx = np.zeros(cap, np.float32); self.fdy = np.ones(cap, np.float32)
        self.fspeed = np.zeros(cap, np.float32)
        self.echo = np.zeros(cap, np.float32)      # 2nd ring strength

    def add(self, now, x, y, col, amp=1.0, speed=8.0, life=2.0, width=0.9,
            fall=0.0, fall_dir=(0.0, 1.0), fall_speed=30.0, echo=0.45):
        # Reuse the slot whose ripple ended longest ago.
        end = self.t_imp + self.life
        i = int(np.argmin(end))
        self.x[i], self.y[i] = x, y
        self.t_imp[i] = now + fall
        self.col[i] = col
        self.amp[i], self.speed[i], self.life[i] = amp, speed, life
        self.width[i], self.fall[i] = width, fall
        self.fdx[i], self.fdy[i] = fall_dir
        self.fspeed[i], self.echo[i] = fall_speed, echo

    def render(self, now, out, flash=1.0, max_r=None):
        age = now - self.t_imp
        live = (age > -self.fall) & (age < self.life)
        if not live.any():
            return
        idx = np.nonzero(live)[0]
        a = age[idx]
        landed = a >= 0.0
        acc = self._acc
        acc.fill(0.0)
        if landed.any():
            self._rings(idx[landed], a[landed], acc, flash, max_r)
        if not landed.all():
            self._streaks(idx[~landed], -a[~landed], acc)
        out += acc.transpose(1, 2, 0)

    def _place(self, x, y, kx, ky):
        """For drops at (x, y) drawn in rectangles of half-size (kx, ky)
        around the nearest pixel: how far each drop is from that pixel,
        and where its rectangle goes once cut off at the panel edge."""
        ix, iy = np.rint(x), np.rint(y)
        x0 = ix.astype(np.int64) - kx; y0 = iy.astype(np.int64) - ky
        left = np.maximum(x0, 0); right = np.minimum(x0 + 2 * kx + 1, self.w)
        top = np.maximum(y0, 0); bottom = np.minimum(y0 + 2 * ky + 1, self.h)
        where = (top.tolist(), bottom.tolist(), left.tolist(), right.tolist(),
                 (top - y0).tolist(), (left - x0).tolist())
        return x - ix, y - iy, where

    @staticmethod
    def _paste(acc, blk, where, first):
        """Add the rectangles `blk` (one per drop, three colour planes each;
        drops `first`... of `where`) into the working picture."""
        top, bottom, left, right, p, q = where
        for j in range(len(blk)):
            i = first + j
            t, b, l, r = top[i], bottom[i], left[i], right[i]
            if b > t and r > l:
                acc[:, t:b, l:r] += blk[j, :, p[i]:p[i] + b - t, q[i]:q[i] + r - l]

    def _rings(self, idx, ag, acc, flash, max_r):
        """Landed drops: one or two rings and, just after impact, a flash."""
        r = self.speed[idx] * ag
        if max_r is not None:
            r = np.minimum(r, max_r)
        w = self.width[idx]
        # The flash is 0.9 wide whatever the ring; +0.5 because a square
        # is centred on the nearest pixel, not on the drop itself.
        reach = np.maximum(r + self.CUT * w, self.CUT * 0.9) + 0.5
        size = np.searchsorted(self._sizes, reach)
        order = np.argsort(size, kind="stable")     # smallest squares first
        idx, ag, r, w, size = idx[order], ag[order], r[order], w[order], size[order]
        amp = self.amp[idx]
        fade = np.clip(1.0 - ag / self.life[idx], 0.0, 1.0) ** 2
        # Rings thin out as they spread (energy over a growing circle).
        gain = (fade / (1.0 + 0.12 * r) * amp).astype(np.float32)[:, None, None]
        fl = (np.clip(1.0 - ag / 0.22, 0.0, 1.0) * (1.6 * flash) * amp
              ).astype(np.float32)
        echo = self.echo[idx]
        col = self.col[idx][:, :, None, None]
        r = r[:, None, None]; w = w[:, None, None]
        ksize = self._ksize[size]
        fx, fy, where = self._place(self.x[idx], self.y[idx], ksize, ksize)
        cuts = np.searchsorted(size, self._classes).tolist()
        for s in range(len(self.SIZES) + 1):
            lo, hi = cuts[s], cuts[s + 1]
            if lo == hi:
                continue
            if s == len(self.SIZES):                # too big: whole panel
                dx = self._px[None, None, :] - self.x[idx[lo:hi], None, None]
                dy = self._py[None, :, None] - self.y[idx[lo:hi], None, None]
            else:
                o = self._offsets[self.SIZES[s]]
                dx = o[None, None, :] - fx[lo:hi, None, None]
                dy = o[None, :, None] - fy[lo:hi, None, None]
            d = dx * dx + dy * dy
            np.sqrt(d, out=d)                        # distance to the drop
            val = d - r[lo:hi]
            val /= w[lo:hi]
            val *= val
            np.minimum(val, self.FLOOR, out=val)
            np.negative(val, out=val)
            np.exp(val, out=val)                     # the ring
            if echo[lo:hi].any():
                u = d - 0.62 * r[lo:hi]
                u /= w[lo:hi]
                u *= u
                np.minimum(u, self.FLOOR, out=u)
                np.negative(u, out=u)
                np.exp(u, out=u)                     # the second, inner ring
                u *= echo[lo:hi, None, None]
                val += u
            val *= gain[lo:hi]
            lit = np.nonzero(fl[lo:hi])[0]
            if lit.size:
                u = d[lit] / 0.9
                u *= u
                np.minimum(u, self.FLOOR, out=u)
                np.negative(u, out=u)
                np.exp(u, out=u)                     # the impact flash
                u *= fl[lo:hi][lit][:, None, None]
                val[lit] += u
            if s == len(self.SIZES):
                acc += np.einsum('nhw,nc->chw', val, self.col[idx[lo:hi]])
            else:
                self._paste(acc, val[:, None] * col[lo:hi], where, lo)

    def _streaks(self, idx, left, acc):
        """Falling drops (`left` s before impact): a soft dot with a short
        tail, sliding along the fall direction."""
        fx, fy = self.fdx[idx], self.fdy[idx]
        fs = self.fspeed[idx]
        hx = self.x[idx] - fx * fs * left; hy = self.y[idx] - fy * fs * left
        amp = (self.amp[idx] * 0.8)[:, None, None]
        # A streak is drawn from TAIL behind its head to CUT * 0.7 ahead
        # of it and CUT * 0.6 either side. All the streaks of a frame are
        # drawn in one rectangle size: the smallest that holds each of
        # them, centred on the middle of its drawn stretch. (`along` and
        # `perp` below are in units of the fall direction's length, hence
        # the divisions by it.)
        f2 = fx * fx + fy * fy
        whole = bool((f2 < 1e-12).any())        # no direction: no rectangle
        f2 = np.maximum(f2, 1e-12)
        ahead = self.CUT * 0.7
        half = (ahead + self.TAIL) / 2.0
        side = self.CUT * 0.6
        kx = int(math.ceil(float(((np.abs(fx) * half + np.abs(fy) * side) / f2).max()) + 0.5))
        ky = int(math.ceil(float(((np.abs(fy) * half + np.abs(fx) * side) / f2).max()) + 0.5))
        mid = (ahead - self.TAIL) / 2.0 / f2
        ox = fx * mid; oy = fy * mid                 # head -> rectangle centre
        gx = fx[:, None, None]; gy = fy[:, None, None]
        if whole or (2 * kx + 1) * (2 * ky + 1) >= self.w * self.h:
            px = self._px[None, None, :] - hx[:, None, None]
            py = self._py[None, :, None] - hy[:, None, None]
            where = None
        else:
            dx, dy, where = self._place(hx + ox, hy + oy, kx, ky)
            px = (np.arange(-kx, kx + 1, dtype=np.float32)[None, None, :]
                  + (ox - dx)[:, None, None])
            py = (np.arange(-ky, ky + 1, dtype=np.float32)[None, :, None]
                  + (oy - dy)[:, None, None])
        along = px * gx + py * gy                    # + = ahead of the head
        perp = px * gy - py * gx
        perp /= 0.6
        perp *= perp
        # Tail behind the head, a rounder front ahead of it; times the
        # falloff to either side, as one exp.
        e = np.where(along < 0, along / 2.2, -((along / 0.7) ** 2))
        e -= perp
        np.maximum(e, -self.FLOOR, out=e)
        np.exp(e, out=e)
        e *= amp
        if where is None:
            acc += np.einsum('nhw,nc->chw', e, self.col[idx])
        else:
            self._paste(acc, e[:, None] * self.col[idx][:, :, None, None],
                        where, 0)


def _poisson(rng, rate, dt):
    """Number of events in dt for a Poisson process of `rate` per second."""
    return int(rng.poisson(max(rate, 0.0) * dt))


class _TimedAnim(ProceduralAnimation):
    """Shared clock handling for the stateful drop animations: first call
    starts at t=0, dt is capped so a stall never dumps a burst of events,
    and time running backwards restarts cleanly."""

    # Scattered points don't need the --no-e mirror (which would repeat
    # every drop 8 times down the panel); draw into all 32 usable rows.
    NO_E_STYLE = "repeat"

    def __init__(self, width, height, fps=30, seed=0):
        super().__init__(width, height, fps)
        self.rng = np.random.default_rng(seed)
        self._last = None
        self.area = width * height / 4096.0          # relative to 64x64
        self.s = max(width, height) / 64.0           # pixel scale vs 64 wide

    def _dt(self, t):
        if self._last is None or t < self._last:
            self._last = t
            return 0.0
        dt = min(t - self._last, 0.1)
        self._last = t
        return dt


class RainRipples(_TimedAnim):
    """Coloured rain on a dark pond. Starts nearly empty and builds: drops
    fall, land with a tiny flash, and spread as expanding rings that
    overlap and interfere. Where they land, colour pools and slowly
    accumulates, then fades. The rain swells and eases in long waves."""

    def __init__(self, width, height, fps=30, speed=1.0, seed=101,
                 density=1.0):
        super().__init__(width, height, fps, seed)
        self.speed = speed
        self.density = density
        self.eng = _DropEngine(width, height, 48, self.rng)
        self.wet = np.zeros((height, width, 3), np.float32)
        self.hue0 = self.rng.random()

    def generate_frame(self, time):
        t = float(time) * self.speed
        dt = self._dt(t)
        # Build from near-empty over ~90 s, then swell/ease every ~4 min.
        build = 1.0 - math.exp(-t / 45.0)
        swell = 0.55 + 0.45 * math.sin(t * 2 * math.pi / 240.0 - 1.2)
        rate = 9.0 * self.area * self.density * build * swell
        hue = self.hue0 + 0.08 * math.sin(t / 70.0) + t / 900.0
        for _ in range(_poisson(self.rng, rate, dt)):
            x = self.rng.uniform(0, self.width); y = self.rng.uniform(0, self.height)
            h = hue + self.rng.normal(0.0, 0.07)
            col = _hsv(h, self.rng.uniform(0.55, 0.9), 1.0) * 150.0
            self.eng.add(t, x, y, col, amp=self.rng.uniform(0.6, 1.0),
                         speed=self.rng.uniform(6.0, 10.0) * self.s,
                         life=self.rng.uniform(1.8, 3.0),
                         width=0.85 * max(self.s, 0.8),
                         fall=self.rng.uniform(0.15, 0.35),
                         fall_speed=24.0 * self.s)
            # Accumulate: a soft blot of the drop's colour where it lands.
            g = np.exp(-(((self.eng.xx - x) ** 2 + (self.eng.yy - y) ** 2)
                         / (2 * (2.2 * self.s) ** 2)))
            self.wet += g[..., None] * col * 0.10
        self.wet *= math.exp(-dt / 28.0)
        out = np.zeros_like(self.wet)
        out[..., 2] += 3.0                           # faint deep-water floor
        out += self.wet
        self.eng.render(t, out)
        return _knee(out).astype(np.float32)


class PinDrops(_TimedAnim):
    """Tiny pin-prick drops in the dark: a single-pixel glint and a small,
    quick ring. Sparse and quiet."""

    def __init__(self, width, height, fps=30, speed=1.0, seed=202):
        super().__init__(width, height, fps, seed)
        self.speed = speed
        self.eng = _DropEngine(width, height, 32, self.rng)
        self.hue0 = self.rng.random()

    def generate_frame(self, time):
        t = float(time) * self.speed
        dt = self._dt(t)
        rate = 7.0 * self.area * (0.7 + 0.3 * math.sin(t / 23.0))
        for _ in range(_poisson(self.rng, rate, dt)):
            h = self.hue0 + t / 600.0 + self.rng.normal(0.0, 0.12)
            col = _hsv(h, self.rng.uniform(0.3, 0.7), 1.0) * 160.0
            self.eng.add(t, self.rng.uniform(0, self.width),
                         self.rng.uniform(0, self.height), col,
                         amp=self.rng.uniform(0.5, 1.0),
                         speed=3.5 * self.s, life=1.4, width=0.7,
                         echo=0.0)
        out = np.zeros((self.height, self.width, 3), np.float32)
        self.eng.render(t, out, max_r=3.5 * self.s)
        return _knee(out).astype(np.float32)


class Starfield(_TimedAnim):
    """Three depths of stars drifting on a slowly turning diagonal, each
    twinkling on its own, with an occasional shooting star. Mostly dark."""

    def __init__(self, width, height, fps=30, speed=1.0, seed=303,
                 density=1.0):
        super().__init__(width, height, fps, seed)
        self.speed = speed
        n = max(6, int(140 * self.area * density))
        r = self.rng
        self.sx = r.uniform(0, width, n).astype(np.float32)
        self.sy = r.uniform(0, height, n).astype(np.float32)
        self.depth = r.choice([0.35, 0.7, 1.0], n, p=[0.55, 0.3, 0.15]).astype(np.float32)
        self.tw_f = r.uniform(0.3, 1.4, n).astype(np.float32)
        self.tw_p = r.uniform(0, 2 * np.pi, n).astype(np.float32)
        tint = r.choice(3, n, p=[0.6, 0.25, 0.15])
        base = np.array([[205, 215, 255], [255, 225, 190], [190, 240, 255]], np.float32)
        self.col = base[tint]
        self.next_shoot = r.uniform(6.0, 14.0)
        self.shoot = None                            # (x, y, vx, vy, t0)

    def _splat(self, out, x, y, col):
        """Bilinear splat of points (x, y) with colours into out (wrapping)."""
        x0 = np.floor(x).astype(np.int64); y0 = np.floor(y).astype(np.int64)
        fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
        for ox, oy, wgt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)),
                            (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            np.add.at(out, ((y0 + oy) % self.height, (x0 + ox) % self.width),
                      col * wgt)

    def generate_frame(self, time):
        t = float(time) * self.speed
        dt = self._dt(t)
        ang = 0.6 + 0.5 * math.sin(t / 90.0)        # drift heading turns slowly
        vx, vy = math.cos(ang) * 1.4, math.sin(ang) * 1.4
        self.sx = (self.sx + vx * self.depth * dt * self.s) % self.width
        self.sy = (self.sy + vy * self.depth * dt * self.s) % self.height
        tw = 0.55 + 0.45 * np.sin(t * self.tw_f + self.tw_p)
        bright = (self.depth ** 1.3 * tw)[:, None]
        out = np.zeros((self.height, self.width, 3), np.float32)
        self._splat(out, self.sx, self.sy, self.col * bright)
        # Shooting star: a bright head with a fading tail, crossing fast.
        if self.shoot is None and t >= self.next_shoot:
            a = ang + self.rng.uniform(-0.4, 0.4)
            sp = 45.0 * self.s
            self.shoot = (self.rng.uniform(0, self.width), self.rng.uniform(0, self.height),
                          math.cos(a) * sp, math.sin(a) * sp, t)
        if self.shoot is not None:
            x, y, svx, svy, t0 = self.shoot
            age = t - t0
            if age > 0.9:
                self.shoot = None
                self.next_shoot = t + self.rng.uniform(8.0, 22.0)
            else:
                k = np.arange(10, dtype=np.float32)
                px = np.array(x + svx * (age - k * 0.012), np.float32)
                py = np.array(y + svy * (age - k * 0.012), np.float32)
                fade = (1.0 - age / 0.9) * np.exp(-k / 3.0)
                self._splat(out, px, py, np.array([255, 245, 225], np.float32) * fade[:, None])
        return _knee(out).astype(np.float32)


class DiagonalRain(_TimedAnim):
    """Wind-driven coloured rain: streaks slant across the panel at a
    swaying angle and burst into splash rings. Livelier than rain_ripples,
    with stronger colour."""

    def __init__(self, width, height, fps=30, speed=1.0, seed=404,
                 density=1.0):
        super().__init__(width, height, fps, seed)
        self.speed = speed
        self.density = density
        self.eng = _DropEngine(width, height, 64, self.rng)

    def generate_frame(self, time):
        t = float(time) * self.speed
        dt = self._dt(t)
        wind = 0.55 + 0.35 * math.sin(t / 17.0)      # slant from vertical, rad
        fdir = (math.sin(wind), math.cos(wind))
        gust = 0.6 + 0.4 * math.sin(t / 9.0) ** 2
        rate = 34.0 * self.area * self.density * gust
        for _ in range(_poisson(self.rng, rate, dt)):
            h = t / 120.0 + self.rng.choice([0.0, 0.33, 0.66]) + self.rng.normal(0, 0.04)
            col = _hsv(h, 0.85, 1.0) * 190.0
            self.eng.add(t, self.rng.uniform(0, self.width),
                         self.rng.uniform(0, self.height), col,
                         amp=self.rng.uniform(0.7, 1.0),
                         speed=7.0 * self.s, life=1.9, width=0.9,
                         fall=self.rng.uniform(0.25, 0.5), fall_dir=fdir,
                         fall_speed=34.0 * self.s, echo=0.3)
        out = np.zeros((self.height, self.width, 3), np.float32)
        self.eng.render(t, out, flash=1.3)
        return _knee(out).astype(np.float32)


class RippleStorm(_TimedAnim):
    """The flashy one: clusters of drops land together in saturated colour,
    their rings colliding and interfering, with now and then a soft glow
    washing across the whole panel."""

    def __init__(self, width, height, fps=30, speed=1.0, seed=505):
        super().__init__(width, height, fps, seed)
        self.speed = speed
        self.eng = _DropEngine(width, height, 72, self.rng)
        self.next_burst = 0.5
        self.glow_t = -10.0
        self.glow_col = np.zeros(3, np.float32)

    def generate_frame(self, time):
        t = float(time) * self.speed
        dt = self._dt(t)
        if t >= self.next_burst:
            cx = self.rng.uniform(0, self.width); cy = self.rng.uniform(0, self.height)
            h = self.rng.random()
            for _ in range(int(self.rng.integers(4, 10))):
                col = _hsv(h + self.rng.normal(0, 0.05), 0.95, 1.0) * 220.0
                self.eng.add(t + self.rng.uniform(0, 0.6),
                             (cx + self.rng.normal(0, 7 * self.s)) % self.width,
                             (cy + self.rng.normal(0, 7 * self.s)) % self.height,
                             col, amp=self.rng.uniform(0.7, 1.0),
                             speed=self.rng.uniform(9.0, 14.0) * self.s,
                             life=self.rng.uniform(1.6, 2.4), width=1.0)
            self.next_burst = t + self.rng.uniform(0.7, 2.2)
            if self.rng.random() < 0.18:
                self.glow_t = t
                self.glow_col = _hsv(h + 0.5, 0.6, 1.0) * 70.0
        out = np.zeros((self.height, self.width, 3), np.float32)
        g = t - self.glow_t
        if 0.0 <= g < 1.5:
            out += self.glow_col * (math.sin(math.pi * g / 1.5) ** 2)
        self.eng.render(t, out, flash=1.6)
        return _knee(out).astype(np.float32)


class SlowTide(ProceduralAnimation):
    """The quiet one. A dark field where faint light slowly gathers, drifts
    and changes shape over minutes. Most of the panel stays near black;
    glowing regions build, merge and dissolve so gradually you notice the
    change rather than the motion."""

    PALETTE = [(0.00, (20, 40, 110)), (0.30, (40, 120, 140)),
               (0.55, (110, 60, 150)), (0.80, (170, 80, 90))]

    def __init__(self, width, height, fps=30, speed=1.0, seed=77, palette=None):
        super().__init__(width, height, fps)
        ys, xs = np.mgrid[0:height, 0:width].astype(np.float32)
        u = 64.0 / max(width, height)               # isotropic, 64 px reference
        self.x = xs * u / 64.0 * 2.2; self.y = ys * u / 64.0 * 2.2
        self.speed = speed
        self.noise = _ValueNoise3D(16, seed)
        self.noise2 = _ValueNoise3D(16, seed + 1)
        self.lut = _build_palette_lut(_resolve_palette(palette, self.PALETTE))

    def generate_frame(self, time):
        t = float(time) * self.speed
        z = t * 0.012
        wx = (_fbm(self.noise2, self.x * 0.7, self.y * 0.7, z * 0.6 + 5.0, 3) - 0.5) * 1.4
        f = _fbm(self.noise, self.x + wx, self.y - wx * 0.6, z, 4)
        # Only the high parts of the field glow; the rest is dark space.
        lo = 0.50 + 0.06 * math.sin(t / 53.0)
        glow = np.clip((f - lo) / 0.28, 0.0, 1.0) ** 1.6
        build = 1.0 - math.exp(-t / 40.0)
        breathe = 0.75 + 0.25 * math.sin(t / 37.0)
        col = _map_lut(self.lut, (f * 1.3 + t / 400.0) % 1.0)
        return (col * (glow * build * breathe)[..., None] * 1.9).astype(np.float32)


class PanelTest(ProceduralAnimation):
    """Wiring check: 8 horizontal stripes, 8 rows each, top to bottom red,
    orange, yellow, green, cyan, blue, purple, white, plus a white column
    down the left edge. On a correctly set-up panel you see all 8 stripes
    in that order, full width, with the white line on the left. Which
    stripes appear, repeat or go missing pins down address/E problems."""

    COLORS = [(255, 0, 0), (255, 110, 0), (255, 230, 0), (0, 220, 0),
              (0, 220, 220), (0, 0, 255), (170, 0, 255), (255, 255, 255)]

    def generate_frame(self, time):
        f = np.zeros((self.height, self.width, 3), np.float32)
        band = max(1, self.height // 8)
        for y in range(self.height):
            f[y, :] = self.COLORS[min(y // band, 7)]
        f *= 0.5
        f[:, 0] = 255.0
        return f


# --- Nebula montage ---------------------------------------------------------

_LUMA = np.array([0.299, 0.587, 0.114], np.float32)


def _box_blur(a, r):
    """Separable box blur of radius r pixels (edges repeated)."""
    r = int(r)
    if r <= 0:
        return a
    for axis in (0, 1):
        pad = [(0, 0)] * a.ndim
        pad[axis] = (r, r)
        ap = np.pad(a, pad, mode='edge')
        n = a.shape[axis]
        a = sum(np.take(ap, np.arange(d, d + n), axis=axis)
                for d in range(2 * r + 1)) / (2 * r + 1)
    return a.astype(np.float32)


def _dilate(a, r):
    """Separable max filter of radius r pixels."""
    r = int(r)
    for axis in (0, 1):
        pad = [(0, 0)] * a.ndim
        pad[axis] = (r, r)
        ap = np.pad(a, pad, mode='edge')
        n = a.shape[axis]
        a = np.maximum.reduce([np.take(ap, np.arange(d, d + n), axis=axis)
                               for d in range(2 * r + 1)])
    return a


def _smooth(x):
    """Smoothstep of x clamped to 0..1."""
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def _grade(a, sat, gain, gamma, tint=(1.0, 1.0, 1.0)):
    """Contrast (gamma, gain), saturation and tint for a 0..255 picture."""
    c = 255.0 * (np.clip(a, 0.0, 255.0) / 255.0) ** gamma * gain
    grey = (c @ _LUMA)[..., None]
    return (np.clip(grey + (c - grey) * sat, 0.0, 255.0)
            * np.array(tint, np.float32)).astype(np.float32)


def _turn_hue(a, deg):
    """Turn every colour of a 0..255 picture `deg` degrees round the colour
    wheel while keeping each pixel's brightness.

    The turn is a rotation of the chroma plane in YIQ, so luma (Y) is
    untouched and colours keep their distances from one another: what was
    opposite stays opposite. A turned colour can land outside what the
    LEDs can show (a channel below 0 or above 255); rather than clip it,
    which would change its brightness, that pixel's colour is pulled
    toward its own grey until it fits."""
    rgb2yiq = np.array([[0.299, 0.587, 0.114],
                        [0.596, -0.274, -0.322],
                        [0.211, -0.523, 0.312]], np.float32)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    turn = np.array([[1, 0, 0], [0, c, -s], [0, s, c]], np.float32)
    out = a @ (np.linalg.inv(rgb2yiq) @ turn @ rgb2yiq).T
    y = (a @ rgb2yiq[0])[..., None]
    d = out - y
    with np.errstate(divide='ignore', invalid='ignore'):
        k = np.where(d > 0, (255.0 - y) / d, np.where(d < 0, -y / d, np.inf))
    k = np.clip(k.min(axis=-1, keepdims=True), 0.0, 1.0)
    return np.clip(y + d * k, 0.0, 255.0).astype(np.float32)


def _fill_behind(c, known, u):
    """c where known ~ 1, continued smoothly into the area where known ~ 0.

    Used to give a depth layer something plausible behind the layers in
    front of it: the colours around the hole are blurred in, from the
    nearest surroundings first, then from further out."""
    out = np.zeros_like(c)
    remaining = np.ones(known.shape, np.float32)
    weighted = c * known[..., None]
    for r in (2, 4, 8, 16):
        r = max(1, int(round(r * u)))
        kb = _box_blur(known, r)
        conf = np.clip(kb / 0.25, 0.0, 1.0)
        out += ((remaining * conf)[..., None] * _box_blur(weighted, r)
                / np.maximum(kb, 1e-4)[..., None])
        remaining *= 1.0 - conf
    out += remaining[..., None] * (weighted.sum((0, 1)) / max(float(known.sum()), 1e-4))
    return (weighted + out * (1.0 - known)[..., None]).astype(np.float32)


class NebulaMontage(ProceduralAnimation):
    """A slow montage of real nebula photographs (Hubble, Webb, Spitzer).

    Each nebula holds for `hold` seconds while it gently breathes and its
    stars twinkle, then gives way to the next over `fade` seconds. Images
    live in ledctl/assets/nebulae; extra .png/.jpg files dropped there
    join the end of the montage.

    look='enhanced' (default) makes the photos more alive: richer colour
    and contrast, deeper blacks, extra sharpness (`sharpen`, 0 = none)
    and a soft glow that swells around the bright regions.
    look='realistic' shows the photographs as they are, with only the
    breathing and twinkling.

    Each full pass through the nebulae is shown in a different colour
    scheme: every colour is turned the same amount round the colour
    wheel, so the colours keep their relationships to one another and
    every pixel keeps its brightness. `palettes` (default 4) is how many
    schemes there are before the true colours come round again: with 4,
    passes 1 to 3 are turned 90, 180 and 270 degrees and pass 4 is back
    in the true colours. palettes=1 always shows the true colours. The
    change of scheme happens inside the ordinary fade from the last
    nebula of one pass to the first of the next.

    depth > 0 (off by default) splits each photograph into layers:
      deep  - the faint haze and the sky: dimmer, cooler, less saturated
      mid   - the body of the gas
      near  - the bright cores and ridges: crisp, saturated, glowing
    plus the stars. Depth is judged from broad brightness (dim = far,
    bright = near). The layers are stacked back to front, each with its
    own slow breathing, the plane of focus drifts between them, and
    between nebulae they change in turn (cores first out, last in).
    It is off by default because on the 64x64 panel driven by a Pi 3 at
    7-bit colour it looked juttery: nearly every pixel is changing
    brightness all the time, and those changes show as small steps.
    depth=1 is the full effect, up to 1.5 for stronger separation.

    The picture itself holds still by default (drift=0): on a 64x64 panel,
    sliding a sharp photo by fractions of a pixel makes stars and detail
    hop between LEDs, which reads as jitter. drift=1 turns a slow pan,
    zoom and gas flow back on.
    """

    ORDER = ['orion', 'helix', 'carina_cliffs', 'ring', 'crab', 'veil',
             'horsehead', 'tarantula', 'southern_ring', 'rosette', 'pillars',
             'bubble', 'mystic_mountain', 'helix_infrared', 'flame']
    MARGIN = 1.12        # images are kept this much larger than the frame
    _resume = 0          # next nebula to start on (survives re-creation,
                         # so a playlist picks up where the montage left off)
    _resume_cycle = 0    # ...and which pass through the nebulae it is on
    _prepared = {}       # processed pictures, so that re-creation is instant

    def __init__(self, width, height, fps=30, speed=1.0, hold=60.0,
                 fade=30.0, twinkle=1.0, breathe=1.0, look='enhanced',
                 sharpen=0.7, palettes=4, depth=0.0, drift=0.0, seed=11):
        super().__init__(width, height, fps)
        from pathlib import Path
        self.speed = speed
        self.hold = max(float(hold), 0.0)
        self.fade = max(float(fade), 0.1)
        self.twinkle = twinkle
        self.breathe = breathe
        self.enhanced = str(look).lower() != 'realistic'
        self.sharpen = max(float(sharpen), 0.0) if self.enhanced else 0.0
        self.palettes = max(int(palettes), 1)
        self.depth = min(max(float(depth), 0.0), 1.5) if self.enhanced else 0.0
        self.layered = self.depth > 0
        self.drift = max(float(drift), 0.0)
        # Spare picture around the frame is only needed when it moves.
        self.MARGIN = 1.12 if self.drift > 0 else 1.0
        folder = Path(__file__).resolve().parent.parent / 'assets' / 'nebulae'
        found = {p.stem: p for p in sorted(folder.glob('*'))
                 if p.suffix.lower() in ('.png', '.jpg', '.jpeg')}
        names = [n for n in self.ORDER if n in found]
        names += [n for n in found if n not in names]
        if not names:
            raise RuntimeError(f"nebula_montage: no images in {folder}")

        self.W2 = int(math.ceil(width * self.MARGIN))
        self.H2 = int(math.ceil(height * self.MARGIN))
        self._unit = max(self.W2, self.H2) / 64.0     # blur radii scale with size
        self._extra_stars = int(round(10 * width * height / 4096.0))
        self._seed = seed
        rng = np.random.default_rng(seed)
        yy, xx = np.mgrid[0:self.H2, 0:self.W2].astype(np.float32)
        # Smooth phase field: makes the brightness swell travel through
        # the picture instead of pulsing everywhere at once.
        u, v = xx / max(self.W2, self.H2), yy / max(self.W2, self.H2)
        self.wave = (2.2 * np.sin(3.1 * u + 1.7 * v + 0.4)
                     + 1.6 * np.sin(-2.3 * u + 2.9 * v + 2.0)).astype(np.float32)
        self.wave2 = (2.0 * np.sin(2.6 * u - 2.1 * v + 1.1)
                      + 1.8 * np.sin(1.4 * u + 3.3 * v + 4.0)).astype(np.float32)
        self._gy, self._gx = yy, xx
        # Every pixel has its own slow twinkle clock (only stars use it).
        self.rate = rng.uniform(0.5, 1.9, (self.H2, self.W2)).astype(np.float32)
        self.phase = rng.uniform(0, 2 * np.pi, (self.H2, self.W2)).astype(np.float32)
        self._paths = [found[name] for name in names]
        self.n = len(self._paths)
        self.pics = {}
        self.start = NebulaMontage._resume % self.n
        self.start_cycle = NebulaMontage._resume_cycle % self.palettes
        self._pic(self.start, self.start_cycle)
        self._xs = np.arange(width, dtype=np.float32) - (width - 1) / 2.0
        self._ys = np.arange(height, dtype=np.float32) - (height - 1) / 2.0

    # -- preparing a picture ------------------------------------------------

    def _pic(self, i, cycle=0):
        """Picture i in the colour scheme of pass `cycle`, processed on
        first use. Each one takes a moment on a Pi, so they are prepared
        one at a time, shortly before they are needed, instead of all at
        start-up. The colour turn is done here, once, so it costs nothing
        per frame."""
        cycle %= self.palettes
        if (i, cycle) not in self.pics:
            from PIL import Image
            path = self._paths[i]
            hue = cycle * 360.0 / self.palettes
            key = (str(path), path.stat().st_mtime, self.W2, self.H2,
                   self._extra_stars, self.enhanced, self.sharpen, self.depth,
                   self._seed, hue)
            pic = NebulaMontage._prepared.get(key)
            if pic is None:
                im = Image.open(path).convert('RGB')
                sc = max(self.W2 / im.width, self.H2 / im.height)
                rw = max(self.W2, int(math.ceil(im.width * sc)))
                rh = max(self.H2, int(math.ceil(im.height * sc)))
                im = im.resize((rw, rh), Image.LANCZOS)
                x0, y0 = (rw - self.W2) // 2, (rh - self.H2) // 2
                a = np.asarray(im.crop((x0, y0, x0 + self.W2, y0 + self.H2)),
                               dtype=np.float32)
                a = np.clip((a - 6.0) * (255.0 / 249.0), 0.0, 255.0)   # true black
                if hue:
                    a = _turn_hue(a, hue)
                rng = np.random.default_rng([self._seed, i])
                pic = self._split(a, rng) if self.layered else self._single(a, rng)
                NebulaMontage._prepared[key] = pic
            self.pics[(i, cycle)] = pic
        return self.pics[(i, cycle)]

    def _find_stars(self, pic, rng):
        """(mask, soft local colour): stars are small points much brighter
        than their surroundings. Also picks spots for a few extra faint
        stars in the darkest parts of the frame."""
        luma = pic @ _LUMA
        local = _box_blur(pic, 2)
        mask = np.clip((luma - local @ _LUMA - 16.0) / 55.0, 0.0, 1.0)
        dark = np.argwhere(luma < 22.0)
        n = min(len(dark), self._extra_stars)
        extra = [(int(y), int(x), rng.uniform(35, 95) * np.array([0.85, 0.9, 1.0], np.float32))
                 for y, x in (dark[rng.choice(len(dark), n, replace=False)] if n else [])]
        return mask.astype(np.float32), local, extra

    def _single(self, a, rng):
        """One flat picture (look='realistic', or depth=0)."""
        if self.enhanced:
            a = _grade(a, 1.4, 1.12, 1.18)       # deeper blacks, richer colour
        # Find the stars before sharpening, so that sharpening does not
        # turn bright specks of gas into extra twinkling "stars".
        mask, _, extra = self._find_stars(a, rng)
        if self.sharpen > 0:
            # Unsharp mask: push each pixel away from its neighbourhood
            # average, which crisps edges and fine structure.
            a = np.clip(a + self.sharpen * (a - _box_blur(a, 1)), 0.0, 255.0)
        for y, x, col in extra:
            a[y, x] += col
            mask[y, x] = 1.0
        a = np.clip(a, 0.0, 255.0)
        glow = None
        if self.enhanced:
            # Glow: the bright regions, blurred wide, added back softly.
            glow = _box_blur(np.maximum(a - 120.0, 0.0),
                             max(2, int(round(3.5 * self._unit))))
        return {'img': a, 'mask': mask, 'glow': glow}

    def _split(self, a, rng):
        """Split a photograph into deep / mid / near layers plus stars."""
        u, k = self._unit, self.depth
        R = lambda px: max(1, int(round(px * u)))
        mix = lambda flat_v, layer_v: flat_v + (layer_v - flat_v) * k
        flat = _grade(a, 1.4, 1.12, 1.18)
        mask, local, extra = self._find_stars(flat, rng)
        stars = np.maximum(flat - local, 0.0) * mask[..., None] * 1.25
        for y, x, col in extra:
            stars[y, x] += col
        m3 = mask[..., None]
        base = a * (1.0 - m3) + _box_blur(a, 2) * m3        # the photo without its stars

        # Depth from broad brightness: dim haze is far, bright structure is
        # near. Thin bright filaments count as much as broad glows (dilate
        # first), so a nebula's outer wisps stay with it.
        ls = _box_blur(_dilate(base @ _LUMA, R(2)), R(2))
        lo, hi = np.percentile(ls, 30), np.percentile(ls, 93)
        d = np.clip((ls - lo) / max(hi - lo, 12.0), 0.0, 1.0)
        a_mid = _smooth((d - 0.10) / 0.30)      # matte: everything nearer than deep
        a_near = _smooth((d - 0.55) / 0.35)     # matte: the near layer
        am, an = a_mid[..., None], a_near[..., None]

        # Each layer gets its own grade: far = dim, cool, washed out;
        # near = saturated and crisp.
        near_t = _grade(base, mix(1.4, 1.6), 1.12, mix(1.18, 1.15))
        near_t = np.clip(near_t + 0.5 * k * (near_t - _box_blur(near_t, 1)), 0.0, 255.0)
        mid_t = _grade(base, mix(1.4, 1.25), mix(1.12, 1.04), 1.18)
        deep_t = _grade(base, mix(1.4, 1.1), mix(1.12, 0.92), mix(1.18, 1.2),
                        (mix(1.0, 0.96), mix(1.0, 0.99), mix(1.0, 1.05)))
        lower_t = deep_t * (1.0 - am) + mid_t * am           # picture without its near layer
        whole = lower_t * (1.0 - an) + near_t * an

        # Each layer must look right by itself, so the layers in front can
        # fade or blur away without leaving an outline: continue the sky
        # behind the gas, and the gas behind the bright cores. The mid and
        # near layers then hold exactly what must be added (premultiplied
        # by their mattes) for the stack to rebuild the whole picture.
        deep = _fill_behind(deep_t, 1.0 - _smooth(a_mid / 0.15), u)
        mid = np.maximum(lower_t - deep * (1.0 - am), 0.0)
        mid = _fill_behind(mid, 1.0 - _smooth(a_near / 0.15), u)
        near = np.maximum(whole - (deep * (1.0 - am) + mid) * (1.0 - an), 0.0)

        def soft(p):          # out of focus: softer, a little duller and dimmer
            b = _box_blur(p, R(2))
            if b.ndim == 3:
                grey = (b @ _LUMA)[..., None]
                b = (grey + (b - grey) * 0.9) * 0.95
            return b.astype(np.float32)

        return {
            'deep': (deep, soft(deep)),
            'mid': (mid.astype(np.float32), soft(mid), a_mid, soft(a_mid)),
            'near': (near.astype(np.float32), soft(near), a_near, soft(a_near)),
            'stars': (stars * (1.0 - am)).astype(np.float32),         # sky stars
            'sparks_mid': (stars * am * (1.0 - an)).astype(np.float32),   # bright knots
            'sparks_near': (stars * an).astype(np.float32),               # in the gas
            'glow': _box_blur(np.maximum(flat - 120.0, 0.0) * an, R(4)),
        }

    # -- drawing ------------------------------------------------------------

    def _flat(self, pic, t):
        """One un-layered picture at time t."""
        # Twinkle: each star pixel swells and dims on its own slow clock.
        tw = 1.0 + pic['mask'] * (0.55 * self.twinkle) * np.sin(self.rate * t + self.phase)
        # Breathing: a faint brightness swell drifting through the gas.
        swell = 1.0 + 0.07 * self.breathe * np.sin(2 * np.pi * t / 31.0 + self.wave)
        src = pic['img'] * (tw * swell)[..., None]
        if pic['glow'] is not None:
            src = src + pic['glow'] * (0.40 + 0.25 * math.sin(2 * np.pi * t / 41.0))
        return src

    def _layered(self, A, B, p, t):
        """The layer stack at time t. p is None while picture A holds, or
        0..1 through the change from picture A to picture B."""
        b, k = self.breathe, min(self.depth, 1.0)
        # Rack focus: the plane of sharpness drifts from the bright cores
        # (1) back toward the haze (0) and returns, about once a minute.
        phi = 0.68 + 0.32 * math.cos(2 * np.pi * t / 57.0)
        sharp = lambda z: 1.0 - min(1.0, 1.25 * abs(z - phi)) * k
        s_near, s_mid, s_deep = max(sharp(1.0), 0.4), sharp(0.5), sharp(0.0)
        # Each layer breathes on its own clock.
        g_near = 1.0 + 0.09 * b * math.sin(2 * np.pi * t / 29.0)
        g_mid = 1.0 + 0.06 * b * math.sin(2 * np.pi * t / 43.0 + 2.0)
        g_deep = 1.0 + 0.10 * b * math.sin(2 * np.pi * t / 71.0 + 4.0)
        swell = (1.0 + 0.07 * b * np.sin(2 * np.pi * t / 31.0 + self.wave))[..., None]

        if p is None:
            deeps = mids = nears = [(A, 1.0)]
        else:
            # The layers change in turn: bright cores go first, the gas and
            # the sky cross-fade beneath, and the new cores arrive last.
            x = float(_smooth((p - 0.25) / 0.5))
            deeps = [(A, 1.0 - x), (B, x)]
            mids = [(A, 1.0 - float(_smooth((p - 0.15) / 0.55))),
                    (B, float(_smooth((p - 0.30) / 0.55)))]
            nears = [(A, 1.0 - float(_smooth(p / 0.4))),
                     (B, float(_smooth((p - 0.6) / 0.4)))]

        shape = (self.H2, self.W2, 3)
        out = np.zeros(shape, np.float32)
        stars = np.zeros(shape, np.float32)
        sparks = np.zeros(shape, np.float32)
        glow = np.zeros(shape, np.float32)
        for pic, m in deeps:
            if m > 0.002:
                sh, so = pic['deep']
                out += sh * (s_deep * g_deep * m) + so * ((1.0 - s_deep) * g_deep * m)
                stars += pic['stars'] * m
        for key, layers, s, g in (('mid', mids, s_mid, g_mid), ('near', nears, s_near, g_near)):
            for pic, m in layers:
                if m <= 0.002:
                    continue
                sh, so, al_sh, al_so = pic[key]
                alpha = (al_sh * s + al_so * (1.0 - s)) * m
                light = sh * (s * g * m) + so * ((1.0 - s) * g * m)
                if key == 'mid':
                    light = light * swell
                else:
                    glow += pic['glow'] * m
                out = out * (1.0 - alpha)[..., None] + light       # "over"
                sparks += pic['sparks_' + key] * m
        tw = (0.55 * self.twinkle) * np.sin(self.rate * t + self.phase)
        out += stars * ((1.0 + tw) * (0.75 + 0.25 * s_deep))[..., None]
        out += sparks * (1.0 + 0.5 * tw)[..., None]
        out += glow * (0.40 + 0.25 * math.sin(2 * np.pi * t / 41.0))
        return out

    def _resample(self, src, t):
        """Slow flow, zoom and drift (only with drift > 0)."""
        b = self.breathe * self.drift
        if self.enhanced:
            # Flow: nudge every point along a slowly changing field, so
            # the gas seems to drift and billow (about a pixel either way).
            amp = 1.3 * b * max(self.W2, self.H2) / 72.0
            fxs = np.clip(self._gx + amp * np.sin(2 * np.pi * t / 67.0 + self.wave),
                          0.0, self.W2 - 1.001)
            fys = np.clip(self._gy + amp * np.cos(2 * np.pi * t / 79.0 + self.wave2),
                          0.0, self.H2 - 1.001)
            ix = fxs.astype(np.int32); wx = (fxs - ix)[..., None]
            iy = fys.astype(np.int32); wy = (fys - iy)[..., None]
            src = ((src[iy, ix] * (1 - wx) + src[iy, ix + 1] * wx) * (1 - wy)
                   + (src[iy + 1, ix] * (1 - wx) + src[iy + 1, ix + 1] * wx) * wy)
        # Slow zoom and drift inside the spare margin around the frame.
        zoom = 1.08 + 0.03 * b * math.sin(2 * np.pi * t / 97.0)
        k = self.MARGIN / zoom
        mx = (self.W2 - self.width * k) / 2.0
        my = (self.H2 - self.height * k) / 2.0
        sx = (self.W2 - 1) / 2.0 + self._xs * k + 0.8 * mx * b * math.sin(2 * np.pi * t / 131.0)
        sy = (self.H2 - 1) / 2.0 + self._ys * k + 0.8 * my * b * math.cos(2 * np.pi * t / 113.0)
        sx = np.clip(sx, 0.0, self.W2 - 1.001); sy = np.clip(sy, 0.0, self.H2 - 1.001)
        x0 = sx.astype(np.int32); fx = (sx - x0)[None, :, None]
        y0 = sy.astype(np.int32); fy = (sy - y0)[:, None, None]
        rows = src[y0] * (1.0 - fy) + src[y0 + 1] * fy          # (h, W2, 3)
        return rows[:, x0] * (1.0 - fx) + rows[:, x0 + 1] * fx   # (h, w, 3)

    def generate_frame(self, time):
        t = max(float(time), 0.0) * self.speed
        slot = self.hold + self.fade
        k = int(t // slot)
        ph = t - k * slot
        shown = self.start + k          # pictures shown since pass 0 began
        cur, cycle = shown % self.n, self.start_cycle + shown // self.n
        nxt, nxt_cycle = (shown + 1) % self.n, self.start_cycle + (shown + 1) // self.n
        NebulaMontage._resume = nxt
        NebulaMontage._resume_cycle = nxt_cycle % self.palettes
        p = (ph - self.hold) / self.fade if ph > self.hold else None
        A = self._pic(cur, cycle)
        # Get the next picture ready while this one holds. When the next one
        # starts a new pass it is in the next colour scheme, so the fade
        # into it is also the change of scheme.
        B = self._pic(nxt, nxt_cycle) if (p is not None or ph > 1.0) else None
        if self.layered:
            frame = self._layered(A, B, p, t)
        else:
            frame = self._flat(A, t)
            if p is not None:
                a = float(_smooth(p))
                frame = frame * (1.0 - a) + self._flat(B, t) * a
        if self.drift > 0:
            frame = self._resample(frame, t)
        if t < 4.0:
            frame = frame * (t / 4.0)                           # open from black
        if self.enhanced:
            frame = _knee(frame, 190.0)     # glow brightens without whiting out
        return np.clip(frame, 0.0, 255.0).astype(np.float32)


# Registry of available automations
AUTOMATION_REGISTRY = {
    'color_wave': ColorWave,
    'rainbow_cycle': RainbowCycle,
    'plasma': Plasma,
    'fire': Fire,
    'matrix': Matrix,
    'sparkle': Sparkle,
    'strobe': Strobe,
    'breathe': Breathe,
    'checkerboard': Checkerboard,
    'metaballs': Metaballs,
    'plasma_flow': PlasmaFlow,
    'tunnel': Tunnel,
    'aurora': Aurora,
    'dark_matter': DarkMatter,
    'supernova_sampler': SupernovaSampler,
    'supernova_blend': SupernovaBlend,
    'cosmic_drift': CosmicDrift,
    'fireworks_show': FireworksShow,
    'flag_mashup': FlagMashup,
    'ambient_cosmic': AmbientCosmic,
    'ambient_lava': AmbientLava,
    'ambient_aurora': AmbientAurora,
    'ambient_field': AmbientColorField,
    'ambient_ripples': AmbientRipples,
    'ambient_spiral': AmbientSpiral,
    'ambient_sweep': AmbientSweep,
    'ambient_bloom': AmbientBloom,
    'ambient_lavalamp': AmbientLavaLamp,
    'ambient_blobs': AmbientBlobs,
    'ambient_clouds': AmbientClouds,
    'ambient_caustics': AmbientCaustics,
    'ambient_ink': AmbientInk,
    'ambient_smoke': AmbientSmoke,
    'ambient_marble': AmbientMarble,
    'ambient_plasma_noise': AmbientPlasmaNoise,
    'ambient_flowing_lava': AmbientFlowingLava,
    'ambient_nebula': AmbientNebula,
    'ambient_wood': AmbientWood,
    'sky_cycle': SkyCycle,
    'nebula_cycle': NebulaCycle,
    'phyllotaxis': Phyllotaxis,
    'silent_disco': SilentDisco,
    'passing_clouds': PassingClouds,
    'night_clouds': NightClouds,
    'day_to_night': DayToNight,
    'living_sky': LivingSky,
    'rain_ripples': RainRipples,
    'pin_drops': PinDrops,
    'starfield': Starfield,
    'diagonal_rain': DiagonalRain,
    'ripple_storm': RippleStorm,
    'slow_tide': SlowTide,
    'panel_test': PanelTest,
    'nebula_montage': NebulaMontage,
}


def get_automation_info() -> Dict[str, Dict[str, Any]]:
    """Get information about available automations"""
    info = {}
    for name, cls in AUTOMATION_REGISTRY.items():
        # Extract parameters from __init__ signature
        import inspect
        sig = inspect.signature(cls.__init__)
        params = {}
        
        for param_name, param in sig.parameters.items():
            if param_name in ['self', 'width', 'height', 'fps']:
                continue
                
            param_info = {
                'type': param.annotation.__name__ if param.annotation != param.empty else 'any',
                'default': param.default if param.default != param.empty else None
            }
            params[param_name] = param_info
            
        info[name] = {
            'class': cls.__name__,
            'parameters': params,
            'description': cls.__doc__.strip() if cls.__doc__ else ''
        }
        
    return info


def create_automation(name: str, width: int, height: int, 
                     fps: float = 30, **kwargs) -> ProceduralAnimation:
    """Create an automation instance by name"""
    if name not in AUTOMATION_REGISTRY:
        raise ValueError(f"Unknown automation: {name}")
        
    cls = AUTOMATION_REGISTRY[name]
    return cls(width, height, fps, **kwargs)