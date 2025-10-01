from flask import Flask, request, jsonify, send_file

import json
import zlib
import struct
import base64
import segno
import qrcode
import cv2
import pyzbar.pyzbar as pyzb
import io
import numpy as np
import os
from flask import render_template


app = Flask(__name__)


@app.route("/")
def serve_index():
    return render_template("index.html")


formatString = (
    "4s16s"  # scouter, event
    "4s i 2s i 2i i"  # matchInfo: level, number, robotPos, teamNumber, autoStartPos(2), leaveStartingLine
    "4i 2i i i"  # auto: coral(4), scorePosition(2), processor, net
    "4i i i"  # tele: coral(4), processor, net
    "2s i f 4s i i 2s 2s i i i i i i 64s"  # performance: pickupFrom, scoredOpponentProcessor, bargeTimer, finalStatus, gotCoopRP, algaeLeftInReef, driverSkill, defenseRating, speed, diedImmobil, tippy, droppedCoral, droppedAlgae, goodPartner, comments
)


def pack(record):
    scouter_bytes = record["scouter"].encode("utf-8").ljust(4, b"\x00")
    event_bytes = record["event"].encode("utf-8").ljust(16, b"\x00")

    match_info = record["matchInfo"]
    level_bytes = match_info["level"].encode("utf-8").ljust(4, b"\x00")
    robot_position_bytes = match_info["robotPosition"].encode("utf-8").ljust(2, b"\x00")
    auto_start_position = match_info["autoStartPosition"] + [0] * (
        2 - len(match_info["autoStartPosition"])
    )

    auto = record["auto"]
    auto_coral = auto["coral"]
    auto_score_position = auto["scorePosition"] + [0] * (2 - len(auto["scorePosition"]))

    tele = record["tele"]
    tele_coral = tele["coral"]

    performance = record["performance"]
    coral_pickup_bytes = (
        performance["coralPickupFrom"].encode("utf-8").ljust(2, b"\x00")
    )
    final_status_bytes = performance["finalStatus"].encode("utf-8").ljust(4, b"\x00")
    driver_skill_bytes = performance["driverSkill"].encode("utf-8").ljust(2, b"\x00")
    defense_rating_bytes = (
        performance["defenseRating"].encode("utf-8").ljust(2, b"\x00")
    )
    comments_bytes = str(performance["comments"]).encode("utf-8").ljust(64, b"\x00")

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
        auto_coral[0],
        auto_coral[1],
        auto_coral[2],
        auto_coral[3],
        auto_score_position[0],
        auto_score_position[1],
        auto["processor"],
        auto["net"],
        tele_coral[0],
        tele_coral[1],
        tele_coral[2],
        tele_coral[3],
        tele["processor"],
        tele["net"],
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
        comments_bytes,
    )
    return binaryRecord


@app.route("/encode", methods=["POST"])
def encode_api():

    try:
        records = request.get_json()
        if not isinstance(records, list):
            return jsonify({"error": "Input must be a JSON array of records."}), 400
        num_records = len(records)
        packed_records = b""
        for rec in records:
            packed_records += pack(rec)
        header = struct.pack("i", num_records)
        binaryRecord = header + packed_records
        compressed = zlib.compress(binaryRecord)
        encode = base64.z85encode(compressed)

        qr = segno.make_qr(encode, error="H")
        buf = io.BytesIO()
        qr.save(buf, kind="png", scale=5)
        buf.seek(0)
        return send_file(
            buf, mimetype="image/png", as_attachment=False, download_name="code.png"
        )
    except Exception as e:
        print(str(e))
        return jsonify({"error": str(e)}), 400


@app.route("/decode", methods=["POST"])
def decode_api():

    try:
        if "file" not in request.files:
            return jsonify({"error": "No file uploaded"}), 400
        file = request.files["file"]
        print("Received file type:", file.content_type)
        in_bytes = file.read()
        file.seek(0)
        print("File size:", len(file.read()))
        file.seek(0)

        file_bytes = np.frombuffer(in_bytes, np.uint8)
        img = cv2.imdecode(file_bytes, cv2.IMREAD_GRAYSCALE)
        height, width = img.shape #type:ignore
        print(f"Original size: {width}x{height}")
        if max(height, width) > 1000:
            scale = 1000 / max(height, width)
            new_width = int(width * scale)
            new_height = int(height * scale)
            img = cv2.resize(img, (new_width, new_height)) #type:ignore
            print(f"Resized to: {new_width}x{new_height}")
        decoded = pyzb.decode(img)
        if not decoded:
            print("trying adaptive threshold")
            adaptive = cv2.adaptiveThreshold(img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)#type:ignore
            decoded = pyzb.decode(adaptive, symbols=[pyzb.ZBarSymbol.QRCODE])
            print(f"adaptive threshold found: {len(decoded)} codes")
        
        if not decoded:
            print(decoded)
            return jsonify({"error": "No QR code detected"}), 400
        hexText = decoded[0].data.decode("utf-8")
        rawBytes = base64.z85decode(hexText)
        binaryRecord = zlib.decompress(rawBytes)
        header_size = 4
        num_records = struct.unpack("i", binaryRecord[:header_size])[0]
        offset = header_size
        results = []
        record_size = struct.calcsize(formatString)
        for i in range(num_records):
            unpacked = struct.unpack(
                formatString, binaryRecord[offset : offset + record_size]
            )
            result = {
                "scouter": unpacked[0].rstrip(b"\x00").decode("utf-8"),
                "event": unpacked[1].rstrip(b"\x00").decode("utf-8"),
                "matchInfo": {
                    "level": unpacked[2].rstrip(b"\x00").decode("utf-8"),
                    "number": unpacked[3],
                    "robotPosition": unpacked[4].rstrip(b"\x00").decode("utf-8"),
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
                    "coralPickupFrom": unpacked[23].rstrip(b"\x00").decode("utf-8"),
                    "scoredOpponentProcessor": unpacked[24],
                    "bargeTimer": unpacked[25],
                    "finalStatus": unpacked[26].rstrip(b"\x00").decode("utf-8"),
                    "gotCoopRP": unpacked[27],
                    "algaeLeftInReef": unpacked[28],
                    "driverSkill": unpacked[29].rstrip(b"\x00").decode("utf-8"),
                    "defenseRating": unpacked[30].rstrip(b"\x00").decode("utf-8"),
                    "speedRating": unpacked[31],
                    "diedImmobil": unpacked[32],
                    "tippy": unpacked[33],
                    "droppedCoral": unpacked[34],
                    "droppedAlgae": unpacked[35],
                    "goodPartner": unpacked[36],
                    "comments": unpacked[37].rstrip(b"\x00").decode("utf-8"),
                },
            }
            results.append(result)
            offset += record_size
        return jsonify({"records": results})
    except Exception as e:
        print(str(e))
        print(e)
        print("=================")
        return jsonify({"error": str(e)}), 400


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
