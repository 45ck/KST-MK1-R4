# Compare FA-01 with a desk pendulum recording

**Current status — no physical record supplied.** The frozen prediction is 0.906894282 seconds per ideal cycle. This is the [nominal frictionless reference](../bench/reference.json) at 5°, distinct from the [Rust example with drag](../docs/PENDULUM.md). The comparison asks whether measured timing agrees with that one prediction.

The command uses Python 3.10+ and its standard library. Run it from the project root. It does not write files or contact external services.

```sh
python observations/check.py
python -m unittest discover -s tests -p test_observations.py -v
python observations/check.py "$HOME/fa01/trial.json"
```

The first command reports `no_data` and exits with status 2. The second exercises synthetic controls in temporary folders. The third requires a real local manifest or an explicitly labelled synthetic one.

## Retain the evidence locally

Keep the whole folder outside this repository. The ignored root directory `private/` also works. Use neutral filenames. Keep names and faces out of captures. The checker reads local files and returns counts, periods, uncertainties and SHA-256 digests. Raw records and the report should stay private.

Follow the [bench study](../bench/summary.md#next-measurement). Record the reference digest and the intended comparisons before inspecting the three new releases. Keep failures. For each release retain one distinct original recording and a separate processed CSV. Preserve the mapping between recordings, calibration, extraction steps and source frames in the local record.

Each CSV must have exactly two columns with the header `time_s,angle_deg`. Use elapsed seconds from release and a signed angular position in degrees from vertical. Retain every timestamp at 60 samples per second or faster. Start at zero and end at the first frame at or after six seconds. Do not fill gaps, resample or reuse the same capture.

Use this manifest structure. Replace every `null` with an actual positive measurement or uncertainty allowance. Replace every placeholder digest with the SHA-256 of the indicated file. Run `sha256sum` on Linux or `shasum -a 256` on macOS. All listed files must be in the same directory as the manifest.

```json
{
  "kind": "physical",
  "reference_sha256": "6fdb9cf3a64c2351f7c7e1f87f7ae9d3e28970586579de1e4bfe429c490958f6",
  "mass_g": null,
  "balance_mm": null,
  "angle_error_deg": null,
  "time_error_s": null,
  "trials": [
    {
      "kind": "physical",
      "source": "first.mp4", "source_sha256": "<digest>",
      "trace": "first.csv", "trace_sha256": "<digest>"
    },
    {
      "kind": "physical",
      "source": "second.mp4", "source_sha256": "<digest>",
      "trace": "second.csv", "trace_sha256": "<digest>"
    },
    {
      "kind": "physical",
      "source": "third.mp4", "source_sha256": "<digest>",
      "trace": "third.csv", "trace_sha256": "<digest>"
    }
  ]
}
```

`balance_mm` is the distance from the pivot to the centre of mass. Use positive bounds for timestamp error and angular error from the acquisition process. A synthetic record sets **all four** kind fields to `synthetic` and omits source filenames and source digests. Synthetic and physical records cannot be mixed. A physical declaration produces `physical_self_report`. Hashes check file identity. They cannot establish that a capture is genuine, independent or correctly converted to angles. An independent reviewer must check the raw evidence and calibration.

## Interpret the result

The parser rejects incorrect digests, repeated source files, repeated numerical traces, missing or reversed timestamps, nonfinite values, incomplete windows and inconsistent labels. The 60 Hz interval check permits 10 microseconds of timestamp rounding. The input limits are 12,001 frames and 1 MB per trace.

The crossing detector ignores angles within the reported angular uncertainty. It records a crossing only when opposite signs bracket zero. With seven crossings the period estimate is the elapsed time from the first to the seventh divided by three. The allowance uses the larger of one maximum frame interval or the local bracket width at each endpoint, plus both timestamp allowances, divided by three. This does not model camera perspective or clock drift.

| Decision | Interpretation |
| --- | --- |
| `inside_window` | All three timing intervals lie within ±5% of the frozen prediction and the repeatability and setup checks pass. |
| `outside_window` | At least one repeatable trial lies wholly outside the timing window. |
| `inconclusive` | A trial has too few crossings, ambiguous timing or an interval that spans the limit. |
| `different_setup` | Mass differs from 51.836 g by more than 3% or 1 g, whichever is greater, or balance differs from 132.988 mm by more than 5 mm. |
| `not_repeatable` | A three-cycle period differs from the median of three trials by more than 3%. |
| `no_data` or `invalid_record` | No comparison is available. |

Setup differences take precedence, then timing ambiguity, then repeatability. Inspect all three trial results even when one prevents an overall comparison. Status 0 means inside the timing window, 1 means a completed comparison with a different outcome, and 2 means missing or invalid inputs. Always read the provenance field before interpreting status 0.

The release-angle screen of ±0.5°, a four-frame bracket limit and a 30% half-cycle deviation limit are data-quality assumptions for this experiment. They have no measured calibration. None of these outcomes validates a wearable device or its performance.
