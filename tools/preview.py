"""Lay music from a cue sheet, run the self-check, and print the preview report.

The output is a listening preview. The self-check measures hard faults but cannot
judge fit, associations, or music rights. Someone must listen through and approve
the music before release. Exit status 0 means no hard fault failed; 1 means at
least one failed. Errors in laying the music use another nonzero exit status.
"""

import sys

import i18n
from i18n import t, tprint as print
from lay import lay_music
from check import check_mix, print_check_report, get_exit_code


if __name__ == "__main__":
    cue_sheet_path = sys.argv[1]
    report = lay_music(cue_sheet_path)
    print(t("preview.output", output=report["out"]))
    print(
        t(
            "preview.summary",
            music_in=report["music_in_s"],
            music_out=report["music_out_s"],
            coverage=f"{report['music_film_ratio']:.0%}",
            pause_count=len(report["pauses"]),
            jump_count=len(report.get("jump_cuts", [])),
            ducking_mode=i18n.display(report.get("ducking_mode"), "ducking_mode"),
        )
    )
    for warning in report.get("warnings", []):
        print(t("preview.lay_warning", warning=warning))
    self_check = check_mix(cue_sheet_path)
    print_check_report(self_check)
    sys.exit(get_exit_code(self_check))
