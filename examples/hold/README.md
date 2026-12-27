# SoloForge · Follow the handoff

This directory is a source view of the measurements. The ready-to-run package includes the complete study layout, the offline inputs, and both clients. Use it for the commands below.

**[Run the experiment in your browser](https://axcxz1.github.io/soloforge-release-gate/hold.html)** · [Read the methods](METHOD.md) · [Download the kit](https://axcxz1.github.io/soloforge-release-gate/live-review.zip)

From the repository root, or next to a downloaded copy of the ZIP, run

```sh
python -m zipfile -e live-review.zip .
cd live-review
python verify_all.py
cd native
python detect.py --case 66066
uv run recheck.py
```

The first two Python checks use only the standard library. The uv replay installs the pinned dependencies and uses recorded replies. See the extracted README for source confirmation, the full replay, and the two additional cohorts.

## Files to read

- [direct.py](direct.py) runs all three shadow queues. [late-only.patch](late-only.patch) removes the two writes from the output function. [repaired.py](repaired.py) is the resulting application.
- [output_check.py](output_check.py) separates the function body from the enclosing output operation.
- [receipt.py](receipt.py) compares the expected patch, tickets and receipts when the database is reopened. [recheck.py](recheck.py) instruments that read during independent replays.
- [detect.py](detect.py) uses markers without prompts. [choices.py](choices.py) recomputes the no-model controls. Their relative paths resolve inside the extracted kit.
- [reviewed.patch](reviewed.patch) is a different experiment. It adds a collection-interruption check to the CLI adapter workflow.

Kit SHA-256 in this release is `24fe428e5f43efd84160091f1ef11f7d0d317ca3a97b98d06b2af220fec3024c`.
