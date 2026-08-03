import srt_parser
from pathlib import Path

p2 = Path(r'C:\Users\onyx9\Documents\YTB\video33\0619 (1)(1)_thaisub.srt')
e2 = srt_parser.parse_srt_file(p2)

for i in range(598, 605):
    print(f"e2[{i}]: index={e2[i].index}, time={e2[i].start_time}")
