#qheart

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Pygame--CE-7E3FF2?style=for-the-badge&logo=pygame&logoColor=white" alt="Pygame CE">
  <img src="https://img.shields.io/badge/NumPy-013243?style=for-the-badge&logo=numpy&logoColor=white" alt="NumPy">
  <img src="https://img.shields.io/badge/FFmpeg-007808?style=for-the-badge&logo=ffmpeg&logoColor=white" alt="FFmpeg">
</p>

<p align="center">
  <b>Animated particle heart with neon glow, heartbeat effects and cinematic text reveal.</b>
</p>

## ✨ About

**love.py** is a Python animation project that creates a glowing heart composed of thousands of moving text particles.

The animation features two luminous particles that draw the heart outline, followed by a gradual fill, a realistic heartbeat effect, glowing sparks, and a cinematic `I love you` title reveal.

Designed for fullscreen playback, smooth looping and high-quality video rendering.

## 🚀 Features

- 💜 Heart formed from thousands of text particles
- ✨ Neon glow, bloom and light trails
- 💓 Realistic heartbeat and breathing animation
- 🌌 Purple, violet and magenta color palette
- 🌠 Animated sparks, dust and floating particles
- 🎬 Cinematic `I love you` text reveal
- 🖥️ Fullscreen desktop animation
- 🔄 Seamless animation loop
- 📹 MP4 rendering in Full HD and Full HD portrait
- 📸 PNG frame export
- ⚡ NumPy-powered particle calculations
- 🎨 Smooth gradients, easing functions and pseudo curl-noise

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| Python | Core logic and animation |
| Pygame-CE | Rendering and fullscreen display |
| NumPy | Particle simulation and vector calculations |
| FFmpeg | MP4 video encoding |
| imageio-ffmpeg | Automatic FFmpeg fallback |

## 📦 Installation

Clone the repository:

```bash
git clone https://github.com/USERNAME/love.py.git
cd love.py
```

Install dependencies:

```bash
pip install numpy pygame-ce
```

The script also includes automatic dependency installation.

## ▶️ Usage

Run the fullscreen animation:

```bash
python love.py
```

### Controls

| Key | Action |
|---|---|
| `ESC` | Exit animation |
| `Q` | Quit |
| `SPACE` | Restart animation |
| `F` | Toggle FPS counter |

## 🎥 Video Rendering

Render MP4 videos in the default resolutions:

```bash
python love.py --render
```

Render a custom resolution:

```bash
python love.py --render --size 1920x1080
```

Example portrait resolution:

```bash
python love.py --render --size 1080x1920
```

Videos are exported as:

```text
love_1920x1080.mp4
love_1080x1920.mp4
```

FFmpeg is required for encoding. If it is not installed, the script can use `imageio-ffmpeg` as a fallback.

## 📸 Screenshot Export

Export PNG frames at specific animation timestamps:

```bash
python love.py --snap 5,8,12
```

Specify resolution:

```bash
python love.py --snap 5,8,12 --size 1920x1080
```

Specify output directory:

```bash
python love.py --snap 5,8,12 --out screenshots
```

## ⚙️ Configuration

The animation can be customized directly through constants in `love.py`.

- `PARTICLE_TEXT` — particle text
- `TITLE_TEXT` — final title
- `BG_COLOR` — background color
- `C_VIOLET` — primary violet color
- `C_BRIGHT` — bright particle color
- `BPM` — heartbeat speed
- `N_OUTLINE` — outline particle count
- `N_FILL` — heart fill particle count
- `FPS` — animation frame rate
- `T_TOTAL` — animation duration
- `LOOP` — enable or disable looping

## 📄 License

Personal and educational project.

---

<p align="center">
  <b>Made with 💜 and Python</b>
</p>
