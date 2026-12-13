INSERT INTO transcript_segments BY NAME
SELECT item.* FROM unnest(from_json($rows::JSON, '[
    {"msg_id":"VARCHAR","conversation_id":"VARCHAR","segment_index":"INTEGER",
    "speaker_side":"VARCHAR","speaker_account":"VARCHAR","start_offset_s":"DOUBLE","text":"VARCHAR"}
]')) AS t(item);
