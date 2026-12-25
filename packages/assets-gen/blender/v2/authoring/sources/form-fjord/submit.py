"""python -B submit.py Ulf Skald ... [--steps model,proof,atlas,bake,rank,verify]"""

import sys

import roll

sys.dont_write_bytecode = True
sys.path.insert(1, str(roll.here.parent / "form-foundry"))
from casting import submit

if __name__ == "__main__":
    submit(roll)
