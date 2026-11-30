#!/usr/bin/env bash
set -euo pipefail
python -m pip install -r requirements.txt
python -c "from rifaccess.config import load_config; assert load_config()['data_mode'] == 'synthetic', 'Public build requires synthetic mode'"

# The map and locator use administrative geometry from this reference dataset.
ref=data/external/morocco-communes
mkdir -p "$ref"
git -C "$ref" init -q
git -C "$ref" sparse-checkout set data/v1/geometry
git -C "$ref" fetch --depth 1 --filter=blob:none https://github.com/zkousama/morocco-communes.git 4ec363333fea43e712820e20f59532bac5df0b07
git -C "$ref" checkout --detach FETCH_HEAD
python -m rifaccess.pipeline
