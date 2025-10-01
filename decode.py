
import cv2
import pyzbar.pyzbar as pyzb
import struct
import zlib
import base64
import json
import numpy as np

with open("code.png", "rb") as f:
    in_bytes = f.read()
file_bytes = np.frombuffer(in_bytes, np.uint8)
img = cv2.imdecode(file_bytes, cv2.IMREAD_GRAYSCALE)
height, width = img.shape # type:ignore
print(f"Original size: {width}x{height}")
if max(height, width) > 1000:
    scale = 1000 / max(height, width)
    new_width = int(width * scale)
    new_height = int(height * scale)
    img = cv2.resize(img, (new_width, new_height)) # type:ignore
    print(f"Resized to: {new_width}x{new_height}")
decoded = pyzb.decode(img)
if not decoded:
    print("trying adaptive threshold")
    adaptive = cv2.adaptiveThreshold(img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2) # type:ignore
    decoded = pyzb.decode(adaptive, symbols=[pyzb.ZBarSymbol.QRCODE])
    print(f"adaptive threshold found: {len(decoded)} codes")
if not decoded:
    raise ValueError("No QR code detected")

formatString = (
    "4s16s"             # scouter, event
    "4s i 2s i 2i i"    # matchInfo: level, number, robotPos, teamNumber, autoStartPos(2), leaveStartingLine
    "4i 2i i i"          # auto: coral(4), scorePosition(2), processor, net
    "4i i i"             # tele: coral(4), processor, net
    "2s i f 4s i i 2s 2s i i i i i i 64s"  # performance: pickupFrom, scoredOpponentProcessor, bargeTimer, finalStatus, gotCoopRP, algaeLeftInReef, driverSkill, defenseRating, speed, diedImmobil, tippy, droppedCoral, droppedAlgae, goodPartner, comments
)

hexText = decoded[0].data.decode("utf-8")
rawBytes = base64.z85decode(hexText) 
binaryRecord = zlib.decompress(rawBytes)

header_size = 4
num_records = struct.unpack('i', binaryRecord[:header_size])[0]
offset = header_size
results = []
record_size = struct.calcsize(formatString)
for i in range(num_records):
    unpacked = struct.unpack(formatString, binaryRecord[offset:offset + record_size])
    result = {
        "scouter": unpacked[0].rstrip(b'\x00').decode('utf-8'),
        "event": unpacked[1].rstrip(b'\x00').decode('utf-8'),
        "matchInfo": {
            "level": unpacked[2].rstrip(b'\x00').decode('utf-8'),
            "number": unpacked[3],
            "robotPosition": unpacked[4].rstrip(b'\x00').decode('utf-8'),
            "teamNumber": unpacked[5],
            "autoStartPosition": [unpacked[6], unpacked[7]],
            "leaveStartingLine": unpacked[8],
        },
        "auto": {
            "coral": [unpacked[9], unpacked[10], unpacked[11], unpacked[12]],
            "scorePosition": [unpacked[13], unpacked[14]],
            "processor": unpacked[15],
            "net": unpacked[16],
        },
        "tele": {
            "coral": [unpacked[17], unpacked[18], unpacked[19], unpacked[20]],
            "processor": unpacked[21],
            "net": unpacked[22],
        },
        "performance": {
            "coralPickupFrom": unpacked[23].rstrip(b'\x00').decode('utf-8'),
            "scoredOpponentProcessor": unpacked[24],
            "bargeTimer": unpacked[25],
            "finalStatus": unpacked[26].rstrip(b'\x00').decode('utf-8'),
            "gotCoopRP": unpacked[27],
            "algaeLeftInReef": unpacked[28],
            "driverSkill": unpacked[29].rstrip(b'\x00').decode('utf-8'),
            "defenseRating": unpacked[30].rstrip(b'\x00').decode('utf-8'),
            "speedRating": unpacked[31],
            "diedImmobil": unpacked[32],
            "tippy": unpacked[33],
            "droppedCoral": unpacked[34],
            "droppedAlgae": unpacked[35],
            "goodPartner": unpacked[36],
            "comments": unpacked[37].rstrip(b'\x00').decode('utf-8'),
        }
    }
    results.append(result)
    offset += record_size

print(json.dumps(results, indent=2, ensure_ascii=False))