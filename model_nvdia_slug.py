"""
NVIDIA NIM models under test.
Format: (display_name, model_id)
"""

MODELS = [
    # NVIDIA
    ("Nemotron 3 Ultra", "nvidia/nemotron-3-ultra-550b-a55b"),
    ("Nemotron 3.5 Super", "nvidia/nemotron-3.5-super-vl-120b-a12b"),
    ("Nemotron 3.5 Lightning", "nvidia/nemotron-3.5-lightning-30b-a3b"),
    ("Nemotron 3 Nano Omni", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"),
]

if __name__ == "__main__":
    print(f"{len(MODELS)} models under test:")

    for name, model_id in MODELS:
        print(f"  {name:25s} -> {model_id}")