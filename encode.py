#data from https://docs.google.com/spreadsheets/d/1iAaaejIUV6I3xsykxjjPzClY8YdcEg7V/edit?gid=584315089#gid=584315089

"""
Data Format - List of match records:
{
    "scouter": str,
    "event": str,
    "matchInfo": {
        "level": str,
        "number": int,
        "robotPosition": str,
        "teamNumber": int,
        "autoStartPosition": [int],
        "leaveStartingLine": int
    },
    "auto": {
        "coral": [int, int, int, int],
        "scorePosition": [int],
        "processor": int,
        "net": int
    },
    "tele": {
        "coral": [int, int, int, int],
        "processor": int,
        "net": int
    },
    "performance": {
        "coralPickupFrom": str,
        "scoredOpponentProcessor": int,
        "bargeTimer": float,
        "finalStatus": str,
        "gotCoopRP": int,
        "algaeLeftInReef": int,
        "driverSkill": str,
        "defenseRating": str,
        "speedRating": int,
        "diedImmobil": int,
        "tippy": int,
        "droppedCoral": int,
        "droppedAlgae": int,
        "goodPartner": int,
        "comments": str | int
    }
}
"""

import json
import zlib
import struct
import base64
import segno
import qrcode

with open("data.json","r") as f:
    data = json.load(f) 
    
formatString = (
    "4s16s"             # scouter, event
    "4s i 2s i 2i i"    # matchInfo: level, number, robotPos, teamNumber, autoStartPos(2), leaveStartingLine
    "4i 2i i i"          # auto: coral(4), scorePosition(2), processor, net
    "4i i i"             # tele: coral(4), processor, net
    "2s i f 4s i i 2s 2s i i i i i i 64s"  # performance: pickupFrom, scoredOpponentProcessor, bargeTimer, finalStatus, gotCoopRP, algaeLeftInReef, driverSkill, defenseRating, speed, diedImmobil, tippy, droppedCoral, droppedAlgae, goodPartner, comments
)

#region
def pack(record):
    scouter_bytes = record["scouter"].encode('utf-8').ljust(4, b'\x00')
    event_bytes = record["event"].encode('utf-8').ljust(16, b'\x00')

    match_info = record["matchInfo"]
    level_bytes = match_info["level"].encode('utf-8').ljust(4, b'\x00')
    robot_position_bytes = match_info["robotPosition"].encode('utf-8').ljust(2, b'\x00')
    auto_start_position = match_info["autoStartPosition"] + [0]*(2-len(match_info["autoStartPosition"]))

    auto = record["auto"]
    auto_coral = auto["coral"]
    auto_score_position = auto["scorePosition"] + [0]*(2-len(auto["scorePosition"]))

    tele = record["tele"]
    tele_coral = tele["coral"]

    performance = record["performance"]
    coral_pickup_bytes = performance["coralPickupFrom"].encode('utf-8').ljust(2, b'\x00')
    final_status_bytes = performance["finalStatus"].encode('utf-8').ljust(4, b'\x00')
    driver_skill_bytes = performance["driverSkill"].encode('utf-8').ljust(2, b'\x00')
    defense_rating_bytes = performance["defenseRating"].encode('utf-8').ljust(2, b'\x00')
    comments_bytes = str(performance["comments"]).encode('utf-8').ljust(64, b'\x00')
    #endregion

    binaryRecord = struct.pack(
        formatString,
        scouter_bytes,
        event_bytes,
        level_bytes,
        match_info["number"],
        robot_position_bytes,
        match_info["teamNumber"],
        auto_start_position[0],
        auto_start_position[1],
        match_info["leaveStartingLine"],
        auto_coral[0], auto_coral[1], auto_coral[2], auto_coral[3],
        auto_score_position[0], auto_score_position[1],
        auto["processor"], auto["net"],
        tele_coral[0], tele_coral[1], tele_coral[2], tele_coral[3],
        tele["processor"], tele["net"],
        coral_pickup_bytes,
        performance["scoredOpponentProcessor"],
        performance["bargeTimer"],
        final_status_bytes,
        performance["gotCoopRP"],
        performance["algaeLeftInReef"],
        driver_skill_bytes,
        defense_rating_bytes,
        performance["speedRating"],
        performance["diedImmobil"],
        performance["tippy"],
        performance["droppedCoral"],
        performance["droppedAlgae"],
        performance["goodPartner"],
        comments_bytes
    )
    
    return binaryRecord

num_records = 3
packed_records = b''
for i in range(num_records):
    
    try:
        packed_records += pack(data[i])
    except IndexError as e:
        num_records = i+1
        break

header = struct.pack('i', num_records)
binaryRecord = header + packed_records

compressed = zlib.compress(binaryRecord)


encode = base64.z85encode(compressed)
code = segno.make_qr(encode,error="H")
code.save("code.png",scale = 5) #type:ignore


print(len(binaryRecord))
print(len(compressed))
print(len(encode))