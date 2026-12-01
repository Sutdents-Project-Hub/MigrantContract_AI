"""Generate a ~190 s instrumental bed with MusicGen (audio-prompt continuation). Usage: python gen-music.py <model> <out.wav> <seconds>"""
import sys, time
import numpy as np, soundfile as sf, torch
from transformers import AutoProcessor, MusicgenForConditionalGeneration
MODEL, OUT, TARGET_S = sys.argv[1], sys.argv[2], float(sys.argv[3])
PROMPT = ("Warm, friendly instrumental background music for a software tutorial video. "
          "Light acoustic guitar picking, soft piano chords, gentle marimba melody, subtle claps and shaker, "
          "soft round bass, warm pads. Optimistic, steady and calm, medium tempo 100 BPM, major key, "
          "clean modern production, no vocals.")
torch.manual_seed(7)
dev = "mps" if torch.backends.mps.is_available() else "cpu"
proc = AutoProcessor.from_pretrained(MODEL)
model = MusicgenForConditionalGeneration.from_pretrained(MODEL).to(dev)
sr, fps = model.config.audio_encoder.sampling_rate, model.config.audio_encoder.frame_rate
def gen(sec, prompt_audio=None):
    kw = dict(text=[PROMPT], padding=True, return_tensors="pt")
    if prompt_audio is not None: kw.update(audio=[prompt_audio], sampling_rate=sr)
    inp = {k: v.to(dev) for k, v in proc(**kw).items()}
    with torch.no_grad():
        out = model.generate(**inp, do_sample=True, guidance_scale=3.0, max_new_tokens=int(sec * fps))
    return out[0, 0].float().cpu().numpy()
t0 = time.time(); track = gen(30); sf.write(OUT, track, sr)
print(f"seg0 {len(track)/sr:.1f}s in {time.time()-t0:.0f}s", flush=True)
P, N, XF = 10.0, 20.0, int(0.25 * sr)
def quiet(x):
    # longest run (s) of 0.25 s windows below -40 dBFS RMS
    w = int(0.25 * sr); run = best = 0
    for i in range(0, len(x) - w, w):
        r = np.sqrt(np.mean(x[i:i + w] ** 2)) + 1e-9
        run = run + 1 if 20 * np.log10(r) < -40 else 0; best = max(best, run)
    return best * 0.25
attempt = 0
while len(track) / sr < TARGET_S:
    t1 = time.time(); out = gen(N, track[-int(P * sr):]); cut = int(P * sr)
    q = quiet(out[cut:])
    if q > 0.75 and attempt < 6:
        attempt += 1; torch.manual_seed(100 + attempt + int(len(track) / sr)); print(f"retry: {q:.1f}s quiet", flush=True); continue
    attempt = 0
    if len(out) > cut + 1:
        head = out[cut - XF:cut]; r = np.linspace(0, 1, XF)
        track[-XF:] = track[-XF:] * (1 - r) + head * r; track = np.concatenate([track, out[cut:]])
    else:
        track = np.concatenate([track, out])
    sf.write(OUT, track, sr); print(f"total {len(track)/sr:.1f}s step {time.time()-t1:.0f}s", flush=True)
print("done", flush=True)
