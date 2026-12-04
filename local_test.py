# Mac backup image generator test - asli pipeline jaisa prompt (Dr. Nimbu ka look config se)
import time, pathlib
from hs import local_image, broll
t = time.time()
prompt = broll._scene_prompt({"image_prompt": "Dr. Nimbu giving a big thumbs up with a happy smile in a bright clinic"}, [])
p = local_image.generate(prompt, pathlib.Path("local_test.jpg"), seed=7)
print("OK ->", p, f"({time.time() - t:.0f}s)" if p else "FAIL - upar ka error bhejo")
