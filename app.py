# from flask import Flask, render_template, jsonify, request
# from flask_cors import CORS
# from db import insert_users, get_all_face_embeddings, create_tables
# from face_embedder import extract_embedding_robust
# from face_auth import (
#     Config,
#     detect_face,
#     check_liveness_production,
#     get_performance_stats,
#     align_face_for_arcface,
# )
# import base64
# import numpy as np
# import cv2
# import time
# import logging
# import threading
# from typing import Dict, Optional
# from collections import deque

# # --------------------------------------------------
# # LOGGING SETUP
# # --------------------------------------------------
# logging.basicConfig(
#     level=logging.DEBUG,  # Set to DEBUG for comprehensive logging
#     format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
# )
# logger = logging.getLogger(__name__)

# # --------------------------------------------------
# # FLASK APP SETUP
# # --------------------------------------------------
# app = Flask(__name__)
# app.secret_key = "system_secure_key_x"
# CORS(app)

# create_tables()



# # --------------------------------------------------
# # CONFIGURATION
# # --------------------------------------------------
# LAST_EMBEDDING    = {}
# EMBEDDING_COOLDOWN = 0.25
# STRICT_THRESHOLD  = 0.52
# DUPLICATE_THRESHOLD = 0.40
# PORTABLE_DUPLICATE_THRESHOLD = 0.58
# LOW_QUALITY_DUPLICATE_BONUS = 0.03
# FAR_FACE_DUPLICATE_BONUS = 0.02
# MAX_REGISTRATION_FRAMES = 2
# TOO_CLOSE_FACE_RATIO  = 0.26
# TOO_CLOSE_STREAK_LIMIT = 2

# KNOWN_FACE_CACHE  = []
# KNOWN_FACE_IDS    = []
# KNOWN_FACE_MATRIX = None
# CACHE_LOCK        = threading.Lock()
# CACHE_TIMESTAMP   = 0.0
# session_data: Dict[str, Dict] = {}
# session_locks: Dict[str, threading.Lock] = {}
# _session_locks_guard = threading.Lock()
# _id_counter = 0
# _id_lock    = threading.Lock()

# SESSION_TIMEOUT       = 45
# QUALITY_FAIL_THRESHOLD = 25

# _EMB_MIN_NORM = 0.50   
# _EMB_MIN_VAR  = 2e-4


# # --------------------------------------------------
# # HELPER FUNCTIONS
# # --------------------------------------------------

# def generate_simple_face_id() -> str:
#     global _id_counter
#     with _id_lock:
#         _id_counter += 1
#         return f"{int(time.time()*1000)}{_id_counter:04d}"


# def get_session_lock(client_id: str) -> threading.Lock:
#     with _session_locks_guard:
#         if client_id not in session_locks:
#             session_locks[client_id] = threading.Lock()
#         return session_locks[client_id]


# def reset_session_data() -> Dict:
#     from face_auth import Config
    
#     return {
#         'in_progress':          False,
#         'type':                 None,
#         'final_response_sent':  False,
#         'collected_embeddings': [],
#         'stored_faces':         [],
#         'stored_ids':           [],
#         'stored_matrix':        None,
#         'liveness_passed':      False,
#         'liveness_start':       None,
#         'frame_count':          0,
#         'processed_frame_count': 0,
#         'embedding_attempts':   0,
#         'start_time':           time.time(),
#         'spoof_detected':       False,
#         'first_frame_time':     None,
#         'liveness_complete_time': None,
#         'bad_quality_count':    0,
#         'last_success_time':    None,
#         'last_seen':            time.time(),
#         'blink_state':          'open',
#         'blink_cnt':            0,
#         'blink_frm':            0,
#         'ai_h':                 deque(maxlen=Config.AI_HIST_LEN),
#         'last_physics':         None,
#         'too_close_streak':     0,
#         'spoof_risk_level':     0,
#         'force_new_id':         False,
#     }


# def decode_frame(frame_data: str) -> Optional[np.ndarray]:
#     try:
#         if not frame_data:
#             return None
#         if ',' in frame_data:
#             frame_data = frame_data.split(',')[1]
#         nparr = np.frombuffer(base64.b64decode(frame_data), np.uint8)
#         frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
#         if frame is None:
#             return None
        

#         # if max(frame.shape[:2]) > 800:
#         #     scale = 640 / max(frame.shape[:2])
#         #     frame = cv2.resize(frame, None, fx=scale, fy=scale)

#         h, w = frame.shape[:2]

#         if w > 800:
#             scale = 800 / w
#             frame = cv2.resize(frame, (int(w * scale), int(h * scale  )))
#         return frame
#     except Exception as e:
#         logger.error(f"Frame decode error: {e}")
#         return None


# def should_recompute_embedding(client_id: str) -> bool:
#     now  = time.time()
#     last = LAST_EMBEDDING.get(client_id, 0)
#     if now - last >= EMBEDDING_COOLDOWN:
#         LAST_EMBEDDING[client_id] = now
#         return True
#     return False


# # --------------------------------------------------
# # CACHE MANAGEMENT
# # --------------------------------------------------

# def initialize_face_cache():
#     """
#     Initialize face cache from database with comprehensive logging and validation.
#     """
#     global KNOWN_FACE_CACHE, KNOWN_FACE_IDS, KNOWN_FACE_MATRIX, CACHE_TIMESTAMP
#     with CACHE_LOCK:
#         logger.info("=" * 70)
#         logger.info("🔄 CACHE INITIALIZATION STARTED")
#         logger.info("=" * 70)
        
#         KNOWN_FACE_CACHE  = []
#         KNOWN_FACE_IDS    = []
#         KNOWN_FACE_MATRIX = None
#         CACHE_TIMESTAMP   = time.time()

#         try:
#             users = get_all_face_embeddings()
#             logger.info(f"📊 Database query returned {len(users) if users else 0} faces")
            
#             if not users or len(users) == 0:
#                 logger.warning("⚠️  No faces found in database - empty cache initialized")
#             else:
#                 for idx, (fid, emb_bytes) in enumerate(users):
#                     try:
#                         # Validate embedding bytes
#                         if not emb_bytes or len(emb_bytes) == 0:
#                             logger.error(f"❌ Face {fid}: Empty embedding bytes - skipped!")
#                             continue
                        
#                         # Reconstruct embedding from bytes
#                         emb = np.frombuffer(emb_bytes, dtype=np.float32)
#                         original_norm = float(np.linalg.norm(emb))
                        
#                         if original_norm == 0:
#                             logger.error(f"❌ Face {fid}: Zero-norm embedding - skipped!")
#                             continue
                        
#                         # Normalize
#                         emb = emb / original_norm
                        
#                         KNOWN_FACE_CACHE.append((fid, emb))
#                         KNOWN_FACE_IDS.append(fid)
                        
#                         logger.info(
#                             f"✅ Loaded: face_id={fid}, "
#                             f"embedding_shape={emb.shape}, original_norm={original_norm:.4f}"
#                         )
#                     except Exception as e:
#                         logger.error(f"❌ Error loading face {fid}: {e}")
#                         continue

#                 if KNOWN_FACE_CACHE:
#                     KNOWN_FACE_MATRIX = np.stack([e for _, e in KNOWN_FACE_CACHE]).astype(np.float32)
#                     logger.info(
#                         f"✅ Cache matrix built: "
#                         f"shape={KNOWN_FACE_MATRIX.shape}, faces={len(KNOWN_FACE_CACHE)}"
#                     )
            
#             logger.info("=" * 70)
#             logger.info(f"✅ CACHE INITIALIZATION COMPLETE - {len(KNOWN_FACE_CACHE)} faces ready")
#             logger.info("=" * 70)
            
#         except Exception as e:
#             logger.error(f"❌ CRITICAL: Cache initialization failed: {e}", exc_info=True)
#             raise


# def add_to_face_cache(face_id: str, embedding: np.ndarray):
#     global KNOWN_FACE_MATRIX, CACHE_TIMESTAMP
#     with CACHE_LOCK:
#         n = np.linalg.norm(embedding)
#         if n > 0:
#             embedding = embedding / n
#         KNOWN_FACE_CACHE.append((face_id, embedding))
#         KNOWN_FACE_IDS.append(face_id)
#         row = embedding.astype(np.float32)
#         KNOWN_FACE_MATRIX = (
#             np.expand_dims(row, axis=0)
#             if KNOWN_FACE_MATRIX is None
#             else np.vstack((KNOWN_FACE_MATRIX, row))
#         )
#         CACHE_TIMESTAMP = time.time()
#         logger.info(
#             f"✅ Added to cache: face_id={face_id}, "
#             f"total_faces={len(KNOWN_FACE_CACHE)}, matrix_shape={KNOWN_FACE_MATRIX.shape}"
#         )


# def check_for_duplicate_vectorized(embedding: np.ndarray, threshold: Optional[float] = None):
#     """
#     Check for duplicate with validation and logging.
#     """
#     effective_threshold = float(DUPLICATE_THRESHOLD if threshold is None else threshold)

#     with CACHE_LOCK:
#         # Validate input
#         if embedding is None or embedding.size == 0:
#             logger.warning("⚠️  Duplicate check: Empty input embedding")
#             return False, None, 0.0
        
#         if KNOWN_FACE_MATRIX is None or not KNOWN_FACE_IDS:
#             logger.warning(f"⚠️  Duplicate check: Cache empty (matrix={KNOWN_FACE_MATRIX is None}, ids={len(KNOWN_FACE_IDS)})")
#             return False, None, 0.0
        
#         # Validate cache integrity
#         if KNOWN_FACE_MATRIX.shape[0] != len(KNOWN_FACE_IDS):
#             logger.error(f"❌ CACHE CORRUPTION: matrix rows={KNOWN_FACE_MATRIX.shape[0]} but {len(KNOWN_FACE_IDS)} IDs!")
#             return False, None, 0.0
        
#         # Normalize input embedding
#         input_norm = np.linalg.norm(embedding)
#         if input_norm == 0:
#             logger.error("❌ Duplicate check: Input embedding has zero norm!")
#             return False, None, 0.0
        
#         embedding = embedding / input_norm
        
#         # Dimension check
#         if KNOWN_FACE_MATRIX.shape[1] != embedding.shape[0]:
#             logger.error(
#                 f"❌ Dimension mismatch: cache expects {KNOWN_FACE_MATRIX.shape[1]} "
#                 f"dimensions but got {embedding.shape[0]}"
#             )
#             return False, None, 0.0
        
#         # Compare against all cached faces
#         scores = np.dot(KNOWN_FACE_MATRIX, embedding)
#         idx = int(np.argmax(scores))
#         best_score = float(scores[idx])
#         best_id = KNOWN_FACE_IDS[idx]


        
#         # OLD:
#         # logger.info(
#         #     f"🔍 DUPLICATE CHECK: "
#         #     f"input_norm={input_norm:.4f}, cache_size={len(KNOWN_FACE_IDS)}, "
#         #     f"best_match={best_id}, similarity={best_score:.4f}, threshold={DUPLICATE_THRESHOLD}"
#         # )


#         logger.info(
#             f"🔍 DUPLICATE CHECK: "
#             f"input_norm={input_norm:.4f}, cache_size={len(KNOWN_FACE_IDS)}, "
#             f"best_match={best_id}, similarity={best_score:.4f}, threshold={effective_threshold:.2f}"
#         )
        
#         # OLD:
#         # if best_score >= DUPLICATE_THRESHOLD:
#         #     logger.info(
#         #         f"✅ DUPLICATE DETECTED: {best_id} "
#         #         f"(similarity={best_score:.3f} >= {DUPLICATE_THRESHOLD})"
#         #     )
#         #     return True, best_id, best_score


#         if best_score >= effective_threshold:
#             logger.info(
#                 f"✅ DUPLICATE DETECTED: {best_id} "
#                 f"(similarity={best_score:.3f} >= {effective_threshold:.2f})"
#             )
#             return True, best_id, best_score
        
#         if best_score > 0.30:
#             logger.debug(f"ℹ️  Near match: {best_id} (similarity={best_score:.3f})")
        
#         return False, None, best_score


# def get_device_aware_duplicate_threshold(sess: Optional[Dict]) -> float:
#     """
#     Use a stricter duplicate threshold for portable cameras and softer optics.
#     This keeps registration stable across desktop, mobile, and tablet cameras
#     without changing the liveness or spoof engines.
#     """
#     threshold = max(DUPLICATE_THRESHOLD, STRICT_THRESHOLD)

#     if not sess:
#         return threshold

#     device = str(sess.get('portable_client', sess.get('device', 'desktop'))).lower()
#     camera_profile = str(sess.get('camera_profile', 'normal')).lower()
#     face_ratio = float(sess.get('last_face_ratio', 0.0))

#     if device in ('mobile', 'tablet'):
#         threshold = max(threshold, PORTABLE_DUPLICATE_THRESHOLD)

#     if camera_profile in ('low_light', 'low_quality'):
#         threshold += LOW_QUALITY_DUPLICATE_BONUS
#     elif camera_profile == 'over_sharp':
#         threshold += 0.02

#     if bool(sess.get('far_face')) or face_ratio < 0.10:
#         threshold += FAR_FACE_DUPLICATE_BONUS

#     return min(threshold, 0.68)


# def load_stored_faces(sess: Dict):
#     global CACHE_TIMESTAMP
#     with CACHE_LOCK:
#         sess['stored_faces']  = list(KNOWN_FACE_CACHE)
#         sess['stored_ids']    = list(KNOWN_FACE_IDS)
#         sess['stored_matrix'] = None if KNOWN_FACE_MATRIX is None else KNOWN_FACE_MATRIX.copy()
#         sess['cache_timestamp'] = CACHE_TIMESTAMP
#     logger.info(f"📋 Loaded {len(sess['stored_ids'])} faces into session for duplicate checking")


# def has_registration_spoof_risk(sess: Dict) -> bool:
#     for key in ('photo_streak','screen_streak','replay_streak',
#                 'distance_photo_streak','phone_visible_photo_streak',
#                 'zoom_photo_streak','phone_motion_photo_streak',
#                 'low_light_photo_streak','low_light_rigid_phone_streak',
#                 'low_light_video_streak'):
#         if int(sess.get(key, 0)) >= 2:
#             return True
#     if int(sess.get('raw_photo_streak', 0)) >= 3: return True
#     if int(sess.get('screen_hits', 0))  >= 2:     return True
#     if int(sess.get('replay_hits', 0))  >= 2:     return True
#     return False


# def has_login_spoof_risk(sess: Dict) -> bool:
#     replay_score    = float((sess.get('last_replay_result') or {}).get('score', 0.0))
#     replay_is_true  = bool((sess.get('last_replay_result') or {}).get('is_replay', False))
#     screen_is_true  = bool((sess.get('last_screen_result') or {}).get('is_screen', False))
#     blink_count     = int(sess.get('blink_count', 0))
#     face_ratio      = float(sess.get('last_face_ratio', 0.0))
#     replay_hits     = int(sess.get('replay_hits', 0))
#     replay_streak   = int(sess.get('replay_streak', 0))
#     screen_hits     = int(sess.get('screen_hits', 0))
#     ll_video_streak = int(sess.get('low_light_video_streak', 0))
#     loop_hits       = int(sess.get('loop_hits', 0))

#     repeat_hist = list(sess.get('repeat_hamming_hist', []))
#     repeat_hits = sum(1 for h in repeat_hist if float(h) < 0.020) if repeat_hist else 0

#     if loop_hits >= 2:                                        return True
#     if repeat_hits >= 3 and replay_score >= 45:               return True
#     if (blink_count == 0 and (
#             (replay_is_true and replay_streak >= 1 and replay_score >= 45) or
#             (replay_hits >= 1 and replay_score >= 55) or
#             (ll_video_streak >= 1 and replay_score >= 35) or
#             (screen_is_true and screen_hits >= 1 and replay_score >= 35))):
#         return True
#     if face_ratio >= 0.20:
#         if (replay_score >= 30 and
#                 (replay_is_true or replay_hits>=1 or replay_streak>=1 or loop_hits>=1 or repeat_hits>=2 or screen_is_true)):
#             return True
#         if blink_count == 0 and replay_score >= 25 and (replay_hits >= 1 or screen_hits >= 1):
#             return True
#     return False


# # --------------------------------------------------
# # ROUTES — PAGES
# # --------------------------------------------------

# @app.route("/")
# def home():             return render_template("register.html")

# @app.route("/register")
# def register_page():    return render_template("register.html")

# @app.route("/embed/camera")
# def embed_camera():     return render_template("embed_camera.html")

# @app.route("/login")
# def login_page():       return render_template("login.html")


# # --------------------------------------------------
# # ROUTES — API INIT
# # --------------------------------------------------

# @app.route("/faceapi/api/init_register", methods=["POST"])
# def init_register():
#     try:
#         cid = request.json.get("client_id")
#         if not cid:
#             return jsonify(success=False, error="No client ID"), 400
        
#         logger.info(f"\n{'='*70}")
#         logger.info(f"🔐 REGISTRATION INIT for client {cid}")
#         logger.info(f"{'='*70}")
        
#         with get_session_lock(cid):
#             session_data[cid] = reset_session_data()
#             session_data[cid]['in_progress'] = True
#             session_data[cid]['type']        = 'register'
            
#             # Load stored faces for duplicate checking
#             load_stored_faces(session_data[cid])
            
#             stored_count = len(session_data[cid]['stored_ids'])
        
#         logger.info(
#             f"✅ Registration session initialized:\n"
#             f"   Client: {cid}\n"
#             f"   Cache size: {stored_count} registered users\n"
#             f"   Duplicate detection: {'READY' if stored_count > 0 else 'N/A (empty cache)'}"
#         )
#         logger.info(f"{'='*70}\n")
        
#         return jsonify(success=True)
#     except Exception as e:
#         logger.error(f"❌ Init register error: {e}", exc_info=True)
#         return jsonify(success=False, error=str(e)), 500


# @app.route("/faceapi/api/init_login", methods=["POST"])
# def init_login():
#     try:
#         cid = request.json.get("client_id")
#         if not cid:
#             return jsonify(success=False, error="No client ID"), 400
#         with get_session_lock(cid):
#             session_data[cid] = reset_session_data()
#             session_data[cid]['in_progress'] = True
#             session_data[cid]['type']        = 'login'
#             load_stored_faces(session_data[cid])
#         logger.info(
#             f"🔍 Login initialized for client {cid} "
#             f"({len(session_data[cid]['stored_ids'])} registered users)"
#         )
#         return jsonify(success=True)
#     except Exception as e:
#         logger.error(f"Init login error: {e}", exc_info=True)
#         return jsonify(success=False, error=str(e)), 500




# # def adjust_config_for_device(sess):
# #     if sess.get("device") == "mobile":
# #         Config.MIN_BRIGHTNESS = 5
# #         Config.SIDE_DIFF_THR = 70.0
# #         Config.BACKLIGHT_THR = 35.0
# #         Config.MIN_FACE_SIZE = 60

# #         # Relax spoof detection

# #         Config.PHOTO_SCORE_THR = 65
# #         Config.SCREEN_SCORE_THR = 65

# #         # Motion tolerance
# #         Config.MIN_MOTION_THR = 0.0005
# # --------------------------------------------------
# # ROUTES — MAIN FRAME PROCESSOR
# # --------------------------------------------------





# @app.route("/faceapi/api/process_frame", methods=["POST"])
# def process_frame():
#     cleanup_idle_sessions()

#     cid  = "unknown"
#     lock = None
#     # sess["device"] = data.get("device", "desktop")
#     try:
#         data       = request.get_json(silent=True) or {}
#         cid        = data.get("client_id", "unknown")
#         frame_data = data.get("frame")

#         sess = session_data.get(cid)
#         if not sess or not sess.get('in_progress', False):
#             return jsonify(success=True, stop_sending=True)

#         # OLD:
#         # sess["device"] = data.get("device", "desktop")
#         #
#         # if sess.get("device") == "mobile":
#         #     sess["mode"] = "mobile"
#         #
#         # else:
#         #     sess["mode"] = "desktop"







#         client_device = str(data.get("device", "desktop")).lower()
#         sess["portable_client"] = client_device

#         if client_device in ("mobile", "tablet"):
#             sess["device"] = "mobile"
#             sess["mode"] = "mobile"
#         else:
#             sess["device"] = "desktop"
#             sess["mode"] = "desktop"
            

#         logger.info(f" Device detected: {sess['device']}")

#         sess['last_seen'] = time.time()

#         lock = get_session_lock(cid)
#         if not lock.acquire(blocking=False):
#             return jsonify(success=True, message="Processing...")

#         try:
#             sess = session_data.get(cid)
#             if not sess or not sess['in_progress']:
#                 return jsonify(success=True, stop_sending=True)

#             frame = decode_frame(frame_data)
#             if frame is None:
#                 return jsonify(success=True, message="Invalid frame")

#             if sess['first_frame_time'] is None:
#                 sess['first_frame_time'] = time.time()
#                 logger.info(f"▶️ First frame received for {cid}")

#             face_crop, metadata = detect_face(frame, sess)

#             face_ratio = metadata.get("face_ratio", 0)
            
#             sess["last_face_ratio"] = face_ratio

#             # Distance-based adjust

#             if face_ratio > 0.08:
#                 sess["far_face"] = True
#             else:
#                 sess["far_face"] = False    

#             if face_crop is None or metadata is None:
#                 return jsonify(success=True, message="No face detected")
            
#             from face_embedder import normalize_lighting_advanced
#             face_crop = normalize_lighting_advanced(face_crop)

#             face_crop = cv2.resize(face_crop, (224, 224))

#             from face_auth import analyze_lighting, enhance_for_lighting

#             cond = analyze_lighting(face_crop, sess)
#             face_crop = enhance_for_lighting(face_crop, cond)


#             if "prev_frame" in sess:
#                 prev = sess["prev_frame"]

#                 if prev.shape == face_crop.shape:
#                     face_crop = cv2.resize(face_crop, (prev.shape[1], prev.shape[0]))
                    
#                 diff = np.mean(cv2.absdiff(sess["prev_frame"], face_crop))

#                 if diff < 1.5:
#                     sess["low_motion_frames"] = sess.get("low_motion_frames", 0) + 1

#                 else: 
#                     sess["low_motion_frames"] = 0

            
#             sess["prev_frame"] = face_crop

#             # Reject replay/static frames

#             if sess.get("low_motion_frames", 0) > 10:
#                 sess["in_progress"] = False

#                 return jsonify(
#                     success=True,
#                     message="Possible replay attack detected",
#                     stop_sending=True,
#                     final=True
#                 )
            
#             sess['last_face_ratio'] = float(metadata.get('face_ratio', 0.0))

#             too_close = sess['last_face_ratio'] >= TOO_CLOSE_FACE_RATIO
#             sess['too_close_streak'] = (sess.get('too_close_streak', 0) + 1) if too_close else 0
#             if sess['too_close_streak'] >= TOO_CLOSE_STREAK_LIMIT:
#                 sess['in_progress'] = False
#                 logger.warning(
#                     f"Too-close block for {cid}: "
#                     f"face_ratio={sess['last_face_ratio']:.3f}"
#                 )
#                 return jsonify(
#                     success=True,
#                     message="Too close to camera - move back",
#                     stop_sending=True, final=True
#                 )

#             from face_auth import detect_camera_profile

#             profile = detect_camera_profile(face_crop)
#             sess["camera_profile"] = profile

#             #Adjust behavior

#             if profile == "low_light":
#                 sess["low_light_mode"] = True
            
#             elif profile == "overexposed":
#                 sess["bright_mode"] = True

#             elif profile == "over_sharp":
#                 sess["relax_spoof"] = True


#             # adjust_config_for_device(sess)

#             is_live, status = check_liveness_production(face_crop, metadata, sess, frame)

#             if sess.get('frame_count', 0) % 30 == 0:
#                 try:
#                     ps = get_performance_stats(sess)
#                     if ps:
#                         logger.info(
#                             f"📊 Performance [{cid}]: "
#                             f"FPS={ps.get('fps',0):.1f}, "
#                             f"Processing={ps.get('processing_fps',0):.1f}, "
#                             f"Mode={ps.get('hardware_mode','unknown')}"
#                         )
#                 except Exception as e:
#                     logger.debug(f"Stats error: {e}")

#             terminal_errors = [
#                 "timeout", "screen detected", "photo detected", "photo:",
#                 "fake", "spoof", "video replay", "unable to verify",
#                 "2d image", "very dark", "proper light", "no valid face",
#             ]
#             is_terminal = any(t in status.lower() for t in terminal_errors)
            

#             if is_terminal or sess.get('spoof_detected', False):
#                 sess['in_progress']   = False
#                 sess['spoof_detected'] = True
#                 logger.warning(f"🚫 Spoof/Terminal for {cid}: {status}")
#                 return jsonify(
#                     success=True, message=status, error=status,
#                     stop_sending=True, final=True
#                 )

#             if not is_live:
#                 return jsonify(success=True, message=status)

#             # =================================================================
#             # LIVENESS PASSED
#             # =================================================================

#             if sess.get('liveness_complete_time') is None:
#                 sess['liveness_complete_time'] = time.time()
#                 dur = sess['liveness_complete_time'] - sess['first_frame_time']
#                 logger.info(f"✅ Liveness passed for {cid} in {dur:.2f}s")

#             if not should_recompute_embedding(cid):
#                 return jsonify(success=True, message="Finalizing...")

#             face_for_embedding = face_crop

#             last_physics = sess.get('last_physics')
#             if last_physics and last_physics.get('all_landmarks'):
#                 try:
#                     lm                = last_physics['all_landmarks']
#                     bx, by, bw_, bh_  = metadata['bbox']

#                     left_eye = (
#                         ((lm[33].x  + lm[133].x) / 2.0) * bw_ + bx,
#                         ((lm[33].y  + lm[133].y) / 2.0) * bh_ + by,
#                     )
#                     right_eye = (
#                         ((lm[362].x + lm[263].x) / 2.0) * bw_ + bx,
#                         ((lm[362].y + lm[263].y) / 2.0) * bh_ + by,
#                     )

#                     aligned = align_face_for_arcface(frame, left_eye, right_eye)
                    
#                     if aligned is not None:
#                         face_for_embedding = aligned
#                 except Exception as align_err:
#                     logger.warning(f"Alignment failed for {cid}: {align_err} — using raw crop")

#             embedding, ok = extract_embedding_robust(face_for_embedding, normalize=True)

#             if not ok or embedding is None:
#                 sess['embedding_attempts'] += 1
#                 if sess['embedding_attempts'] > 12:
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="Face unclear - Try again",
#                         stop_sending=True, final=True
#                     )
#                 return jsonify(success=True, message="Processing face...")

#             # Validate embedding quality
#             emb_norm = float(np.linalg.norm(embedding))
#             emb_var  = float(np.var(embedding))
#             logger.debug(f"Embedding quality: norm={emb_norm:.4f}, var={emb_var:.6f}")
            
#             if emb_norm < _EMB_MIN_NORM or emb_var < _EMB_MIN_VAR:
#                 sess['embedding_attempts'] += 1
#                 if sess['embedding_attempts'] > 12:
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="Face unclear - Try again",
#                         stop_sending=True, final=True
#                     )
#                 return jsonify(success=True, message="Processing face...")

#             # ==================================================================
#             # LOGIN
#             # ==================================================================

#             if sess['type'] == 'login':
#                 stored_ids    = sess.get('stored_ids', [])
#                 stored_matrix = sess.get('stored_matrix')
#                 if not stored_ids or stored_matrix is None:
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="No users registered",
#                         stop_sending=True, final=True
#                     )

#                 scores     = np.dot(stored_matrix, embedding)
#                 best_idx   = int(np.argmax(scores))
#                 best_score = float(scores[best_idx])
#                 best_id    = stored_ids[best_idx]

#                 if has_login_spoof_risk(sess) or has_registration_spoof_risk(sess):
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="Spoof suspected - show live face",
#                         stop_sending=True, final=True
#                     )

#                 if sess.get("force_new_id", False):
#                     sess['in_progress'] = False
#                     sess["force_new_id"] = False
#                     logger.warning(f"Login rejected for {cid}: High spoof risk detected")
#                     return jsonify(
#                         success=True, message="Verification failed - show live face",
#                         stop_sending=True, final=True
#                     )

#                 if best_score >= STRICT_THRESHOLD:
#                     sess['in_progress'] = False
#                     total_time = time.time() - sess['start_time']
#                     logger.info(
#                         f"LOGIN SUCCESS: {cid} -> {best_id} "
#                         f"(confidence={best_score:.3f}, time={total_time:.2f}s)"
#                     )
#                     return jsonify(
#                         success=True, message="recognized",
#                         face_id=best_id, confidence=float(best_score),
#                         stop_sending=True, final=True
#                     )

#                 return jsonify(success=True, message=f"Verifying... {int(best_score * 100)}%")

#             # ==================================================================
#             # REGISTER
#             # ==================================================================

#             if has_registration_spoof_risk(sess):
#                 sess['in_progress'] = False
#                 return jsonify(
#                     success=True, message="Photo/Screen suspected - Registration blocked",
#                     stop_sending=True, final=True
#                 )

#             if sess.get("force_new_id", False):
#                 sess['in_progress'] = False
#                 sess["force_new_id"] = False
#                 logger.warning(f"Registration rejected for {cid}: High spoof risk detected")
#                 return jsonify(
#                     success=True, message="Liveness verification failed - try again",
#                     stop_sending=True, final=True
#                 )

#             sess['collected_embeddings'].append(embedding)
#             count = len(sess['collected_embeddings'])
#             logger.debug(f"Registration progress: {count}/{MAX_REGISTRATION_FRAMES}")

#             if count >= MAX_REGISTRATION_FRAMES:
#                 avg    = np.mean(sess['collected_embeddings'], axis=0)
#                 avg   /= np.linalg.norm(avg)
#                 duplicate_threshold = get_device_aware_duplicate_threshold(sess)

#                 # OLD:
#                 # is_dup, dup_id, sim = check_for_duplicate_vectorized(embedding)
#                 #
#                 # if is_dup:
#                 #     sess['in_progress'] = False
#                 #     logger.info(f"✅ DUPLICATE DETECTED: {cid} -> {dup_id} (similarity={sim:.3f})")
#                 #     return jsonify(
#                 #         success=True, message="User already exists",
#                 #         face_id=dup_id, confidence=float(sim),
#                 #         stop_sending=True, final=True
#                 #     )
#                 #
#                 # New flow:
#                 # Confirm duplicate only after averaging the captured registration
#                 # embeddings. Mobile and tablet cameras can produce noisier single
#                 # frames, so delaying this decision avoids false "same person"
#                 # matches for different users.
#                 is_dup, dup_id, sim = check_for_duplicate_vectorized(avg, threshold=duplicate_threshold)

#                 if is_dup:
#                     sess['in_progress'] = False
#                     logger.info(
#                         f"✅ DUPLICATE DETECTED: {cid} -> {dup_id} "
#                         f"(similarity={sim:.3f}, threshold={duplicate_threshold:.2f}, "
#                         f"device={sess.get('portable_client', sess.get('device'))}, "
#                         f"profile={sess.get('camera_profile', 'normal')})"
#                     )
#                     return jsonify(
#                         success=True, message="User already exists",
#                         face_id=dup_id, confidence=float(sim),
#                         stop_sending=True, final=True
#                     )

#                 new_id = generate_simple_face_id()
                
#                 # Save to database
#                 logger.info(f"💾 Saving to database: face_id={new_id}")
#                 insert_users(new_id, avg.astype(np.float32).tobytes())
                
#                 # Add to cache
#                 logger.info(f"📦 Adding to cache: face_id={new_id}")
#                 add_to_face_cache(new_id, avg)
                
#                 sess['in_progress'] = False
#                 total_time = time.time() - sess['start_time']
#                 logger.info(
#                     f"✅ REGISTRATION SUCCESS: {cid} -> {new_id} "
#                     f"(time={total_time:.2f}s, embeddings={count})"
#                 )
#                 return jsonify(
#                     success=True, message="registered",
#                     face_id=new_id, stop_sending=True, final=True
#                 )

#             return jsonify(success=True, message=f"Capturing... {count}/{MAX_REGISTRATION_FRAMES}")

#         finally:
#             if lock and lock.locked():
#                 lock.release()

#     except Exception as e:
#         logger.error(f"❌ Frame processing error for {cid}: {e}", exc_info=True)
#         if lock:
#             try:
#                 lock.release()
#             except Exception:
#                 pass
#         return jsonify(success=False, message=f"Error: {str(e)}")


# # --------------------------------------------------
# # ROUTES — UTILITIES
# # --------------------------------------------------

# @app.route("/api/stats", methods=["GET"])
# def get_stats():
#     try:
#         with CACHE_LOCK:
#             total_users = len(KNOWN_FACE_CACHE)
#         active_sessions = sum(1 for s in session_data.values() if s.get('in_progress', False))
#         return jsonify({
#             "success": True,
#             "total_users": total_users,
#             "active_sessions": active_sessions,
#             "session_count": len(session_data),
#             "thresholds": {"strict": STRICT_THRESHOLD, "duplicate": DUPLICATE_THRESHOLD},
#         })
#     except Exception as e:
#         logger.error(f"Stats error: {e}")
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/debug/cache-info", methods=["GET"])
# def debug_cache_info():
#     """
#     Debug endpoint to check cache status.
#     """
#     try:
#         with CACHE_LOCK:
#             cache_info = {
#                 "cache_exists": KNOWN_FACE_MATRIX is not None,
#                 "total_faces": len(KNOWN_FACE_CACHE),
#                 "face_ids": list(KNOWN_FACE_IDS),
#                 "matrix_shape": KNOWN_FACE_MATRIX.shape if KNOWN_FACE_MATRIX is not None else None,
#                 "cache_timestamp": CACHE_TIMESTAMP,
#                 "cache_age_seconds": round(time.time() - CACHE_TIMESTAMP, 2) if CACHE_TIMESTAMP > 0 else 0,
#             }
        
#         logger.info(f"Cache info requested: {cache_info}")
        
#         return jsonify({
#             "success": True,
#             "cache": cache_info
#         })
#     except Exception as e:
#         logger.error(f"Debug cache info error: {e}")
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/debug/test-duplicate/<face_id>", methods=["GET"])
# def debug_test_duplicate(face_id):
#     """
#     Debug endpoint to test duplicate detection.
#     """
#     try:
#         with CACHE_LOCK:
#             if face_id not in KNOWN_FACE_IDS:
#                 return jsonify({
#                     "success": False,
#                     "error": f"Face ID '{face_id}' not found",
#                     "available_ids": list(KNOWN_FACE_IDS)
#                 }), 404
            
#             idx = KNOWN_FACE_IDS.index(face_id)
#             target_embedding = KNOWN_FACE_CACHE[idx][1]
            
#             # Test duplicate detection
#             is_dup, dup_id, sim = check_for_duplicate_vectorized(target_embedding)
            
#             # Get all scores
#             scores = np.dot(KNOWN_FACE_MATRIX, target_embedding)
#             all_scores = [
#                 {
#                     "face_id": fid,
#                     "similarity": float(scores[i]),
#                     "is_duplicate": float(scores[i]) >= DUPLICATE_THRESHOLD
#                 }
#                 for i, fid in enumerate(KNOWN_FACE_IDS)
#             ]
#             all_scores = sorted(all_scores, key=lambda x: x['similarity'], reverse=True)
        
#         return jsonify({
#             "success": True,
#             "face_id": face_id,
#             "duplicate_detected": is_dup,
#             "duplicate_match": dup_id,
#             "best_similarity": float(sim),
#             "threshold": DUPLICATE_THRESHOLD,
#             "all_matches": all_scores
#         })
#     except Exception as e:
#         logger.error(f"Debug duplicate test error: {e}")
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/api/cache-refresh", methods=["POST"])
# def cache_refresh():
#     """
#     Manually refresh the cache from database.
#     """
#     try:
#         logger.info("📦 Manual cache refresh requested...")
#         initialize_face_cache()
        
#         with CACHE_LOCK:
#             total = len(KNOWN_FACE_CACHE)
        
#         return jsonify({
#             "success": True,
#             "message": f"Cache refreshed with {total} faces",
#             "total_faces": total
#         })
#     except Exception as e:
#         logger.error(f"Cache refresh error: {e}", exc_info=True)
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/faceapi/api/cleanup", methods=["POST"])
# def cleanup_idle_sessions():
#     """Remove sessions that have stopped sending frames (idle > 60 s)."""
#     now       = time.time()
#     to_delete = [
#         cid for cid, sess in session_data.items()
#         if now - sess.get('last_seen', now) > 60
#     ]
#     for cid in to_delete:
#         session_data.pop(cid, None)
#         session_locks.pop(cid, None)
#     if to_delete:
#         logger.info(f"🧹 Removed {len(to_delete)} idle session(s)")
#     return jsonify({"success": True, "removed": len(to_delete)})


# # --------------------------------------------------
# # ENTRY POINT
# # --------------------------------------------------

# if __name__ == "__main__":
#     logger.info("=" * 70)
#     logger.info("🚀 STARTING FLASK FACE AUTH SYSTEM")
#     logger.info("=" * 70)
    
#     logger.info("\n📦 INITIALIZING FACE CACHE FROM DATABASE...")
#     initialize_face_cache()
    
#     # Verify cache
#     with CACHE_LOCK:
#         loaded_count = len(KNOWN_FACE_CACHE)
#         has_matrix = KNOWN_FACE_MATRIX is not None
    
#     logger.info("\n" + "=" * 70)
#     logger.info("✅ STARTUP VERIFICATION")
#     logger.info("=" * 70)
    
#     if loaded_count > 0:
#         logger.info(f"✅ Cache loaded: {loaded_count} faces")
#         logger.info(f"✅ Duplicate detection: READY")
#         logger.info(f"✅ Matrix shape: {KNOWN_FACE_MATRIX.shape}")
#     else:
#         logger.warning(f"⚠️  Cache is EMPTY - first registration will create new ID")
#         logger.warning(f"⚠️  Duplicate detection: Will be available after first registration")
    
#     logger.info(f"\n✅ Configuration:")
#     logger.info(f"   Duplicate threshold: {DUPLICATE_THRESHOLD}")
#     logger.info(f"   Strict threshold: {STRICT_THRESHOLD}")
#     logger.info(f"   Max registration frames: {MAX_REGISTRATION_FRAMES}")
    
#     logger.info(f"\n🔗 DEBUG ENDPOINTS:")
#     logger.info(f"   GET  /debug/cache-info           → Check cache contents")
#     logger.info(f"   GET  /debug/test-duplicate/<id>  → Test duplicate detection")
#     logger.info(f"   POST /api/cache-refresh          → Refresh cache from DB")
#     logger.info(f"   GET  /api/stats                  → System statistics")
    
#     logger.info("\n" + "=" * 70)
#     logger.info("✅ SYSTEM READY - Listening on 0.0.0.0:5000")
#     logger.info("=" * 70 + "\n")
    
#     app.run(host="0.0.0.0", port=5000, threaded=True, debug=False)







# This is the another version of the code which we will take in fututre


# from flask import Flask, render_template, jsonify, request
# from flask_cors import CORS
# from db import insert_users, get_all_face_embeddings, create_tables
# from face_embedder import extract_embedding_robust
# from face_auth import (
#     Config,
#     detect_face,
#     check_liveness_production,
#     get_performance_stats,
#     align_face_for_arcface,
# )
# import base64
# import numpy as np
# import cv2
# import time
# import logging
# import threading
# from typing import Dict, Optional
# from collections import deque

# # --------------------------------------------------
# # LOGGING SETUP
# # --------------------------------------------------
# logging.basicConfig(
#     level=logging.DEBUG,  # Set to DEBUG for comprehensive logging
#     format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
# )
# logger = logging.getLogger(__name__)

# # --------------------------------------------------
# # FLASK APP SETUP
# # --------------------------------------------------
# app = Flask(__name__)
# app.secret_key = "system_secure_key_x"
# CORS(app)

# create_tables()



# # --------------------------------------------------
# # CONFIGURATION
# # --------------------------------------------------
# LAST_EMBEDDING    = {}
# EMBEDDING_COOLDOWN = 0.25
# STRICT_THRESHOLD  = 0.52
# DUPLICATE_THRESHOLD = 0.40
# PORTABLE_DUPLICATE_THRESHOLD = 0.58
# LOW_QUALITY_DUPLICATE_BONUS = 0.03
# FAR_FACE_DUPLICATE_BONUS = 0.02
# # MAX_REGISTRATION_FRAMES = 2
# MAX_REGISTRATION_FRAMES = 3
# TOO_CLOSE_FACE_RATIO  = 0.26
# TOO_CLOSE_STREAK_LIMIT = 2

# KNOWN_FACE_CACHE  = []
# KNOWN_FACE_IDS    = []
# KNOWN_FACE_MATRIX = None
# CACHE_LOCK        = threading.Lock()
# CACHE_TIMESTAMP   = 0.0
# session_data: Dict[str, Dict] = {}
# session_locks: Dict[str, threading.Lock] = {}
# _session_locks_guard = threading.Lock()
# _id_counter = 0
# _id_lock    = threading.Lock()

# SESSION_TIMEOUT       = 45
# QUALITY_FAIL_THRESHOLD = 25

# _EMB_MIN_NORM = 0.50   
# _EMB_MIN_VAR  = 2e-4


# # --------------------------------------------------
# # HELPER FUNCTIONS
# # --------------------------------------------------

# def generate_simple_face_id() -> str:
#     global _id_counter
#     with _id_lock:
#         _id_counter += 1
#         return f"{int(time.time()*1000)}{_id_counter:04d}"


# def get_session_lock(client_id: str) -> threading.Lock:
#     with _session_locks_guard:
#         if client_id not in session_locks:
#             session_locks[client_id] = threading.Lock()
#         return session_locks[client_id]


# def reset_session_data() -> Dict:
#     from face_auth import Config
    
#     return {
#         'in_progress':          False,
#         'type':                 None,
#         'final_response_sent':  False,
#         'collected_embeddings': [],
#         'stored_faces':         [],
#         'stored_ids':           [],
#         'stored_matrix':        None,
#         'liveness_passed':      False,
#         'liveness_start':       None,
#         'frame_count':          0,
#         'processed_frame_count': 0,
#         'embedding_attempts':   0,
#         'start_time':           time.time(),
#         'spoof_detected':       False,
#         'first_frame_time':     None,
#         'liveness_complete_time': None,
#         'bad_quality_count':    0,
#         'last_success_time':    None,
#         'last_seen':            time.time(),
#         'blink_state':          'open',
#         'blink_cnt':            0,
#         'blink_frm':            0,
#         'ai_h':                 deque(maxlen=Config.AI_HIST_LEN),
#         'last_physics':         None,
#         'too_close_streak':     0,
#         'spoof_risk_level':     0,
#         'force_new_id':         False,
#     }


# def decode_frame(frame_data: str) -> Optional[np.ndarray]:
#     try:
#         if not frame_data:
#             return None
#         if ',' in frame_data:
#             frame_data = frame_data.split(',')[1]
#         nparr = np.frombuffer(base64.b64decode(frame_data), np.uint8)
#         frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
#         if frame is None:
#             return None
        
        
#         # if max(frame.shape[:2]) > 800:
#         #     scale = 640 / max(frame.shape[:2])
#         #     frame = cv2.resize(frame, None, fx=scale, fy=scale)

#         h, w = frame.shape[:2]

#         if w > 800:
#             scale = 800 / w
#             frame = cv2.resize(frame, (int(w * scale), int(h * scale  )))
#         return frame
#     except Exception as e:
#         logger.error(f"Frame decode error: {e}")
#         return None


# def should_recompute_embedding(client_id: str) -> bool:
#     now  = time.time()
#     last = LAST_EMBEDDING.get(client_id, 0)
#     if now - last >= EMBEDDING_COOLDOWN:
#         LAST_EMBEDDING[client_id] = now
#         return True
#     return False


# # --------------------------------------------------
# # CACHE MANAGEMENT
# # --------------------------------------------------

# def initialize_face_cache():
#     """
#     Initialize face cache from database with comprehensive logging and validation.
#     """
#     global KNOWN_FACE_CACHE, KNOWN_FACE_IDS, KNOWN_FACE_MATRIX, CACHE_TIMESTAMP
#     with CACHE_LOCK:
#         logger.info("=" * 70)
#         logger.info("🔄 CACHE INITIALIZATION STARTED")
#         logger.info("=" * 70)
        
#         KNOWN_FACE_CACHE  = []
#         KNOWN_FACE_IDS    = []
#         KNOWN_FACE_MATRIX = None
#         CACHE_TIMESTAMP   = time.time()

#         try:
#             users = get_all_face_embeddings()
#             logger.info(f"📊 Database query returned {len(users) if users else 0} faces")
            
#             if not users or len(users) == 0:
#                 logger.warning("⚠️  No faces found in database - empty cache initialized")
#             else:
#                 for idx, (fid, emb_bytes) in enumerate(users):
#                     try:
#                         # Validate embedding bytes
#                         if not emb_bytes or len(emb_bytes) == 0:
#                             logger.error(f"❌ Face {fid}: Empty embedding bytes - skipped!")
#                             continue
                        
#                         # Reconstruct embedding from bytes
#                         emb = np.frombuffer(emb_bytes, dtype=np.float32)
#                         original_norm = float(np.linalg.norm(emb))
                        
#                         if original_norm == 0:
#                             logger.error(f"❌ Face {fid}: Zero-norm embedding - skipped!")
#                             continue
                        
#                         # Normalize
#                         emb = emb / original_norm
                        
#                         KNOWN_FACE_CACHE.append((fid, emb))
#                         KNOWN_FACE_IDS.append(fid)
                        
#                         logger.info(
#                             f"✅ Loaded: face_id={fid}, "
#                             f"embedding_shape={emb.shape}, original_norm={original_norm:.4f}"
#                         )
#                     except Exception as e:
#                         logger.error(f"❌ Error loading face {fid}: {e}")
#                         continue

#                 if KNOWN_FACE_CACHE:
#                     KNOWN_FACE_MATRIX = np.stack([e for _, e in KNOWN_FACE_CACHE]).astype(np.float32)
#                     logger.info(
#                         f"✅ Cache matrix built: "
#                         f"shape={KNOWN_FACE_MATRIX.shape}, faces={len(KNOWN_FACE_CACHE)}"
#                     )
            
#             logger.info("=" * 70)
#             logger.info(f"✅ CACHE INITIALIZATION COMPLETE - {len(KNOWN_FACE_CACHE)} faces ready")
#             logger.info("=" * 70)
            
#         except Exception as e:
#             logger.error(f"❌ CRITICAL: Cache initialization failed: {e}", exc_info=True)
#             raise


# def add_to_face_cache(face_id: str, embedding: np.ndarray):
#     global KNOWN_FACE_MATRIX, CACHE_TIMESTAMP
#     with CACHE_LOCK:
#         n = np.linalg.norm(embedding)
#         if n > 0:
#             embedding = embedding / n
#         KNOWN_FACE_CACHE.append((face_id, embedding))
#         KNOWN_FACE_IDS.append(face_id)
#         row = embedding.astype(np.float32)
#         KNOWN_FACE_MATRIX = (
#             np.expand_dims(row, axis=0)
#             if KNOWN_FACE_MATRIX is None
#             else np.vstack((KNOWN_FACE_MATRIX, row))
#         )
#         CACHE_TIMESTAMP = time.time()
#         logger.info(
#             f"✅ Added to cache: face_id={face_id}, "
#             f"total_faces={len(KNOWN_FACE_CACHE)}, matrix_shape={KNOWN_FACE_MATRIX.shape}"
#         )


# def check_for_duplicate_vectorized(embedding: np.ndarray, threshold: Optional[float] = None):
#     """
#     Check for duplicate with validation and logging.
#     """
#     effective_threshold = float(DUPLICATE_THRESHOLD if threshold is None else threshold)

#     with CACHE_LOCK:
#         # Validate input
#         if embedding is None or embedding.size == 0:
#             logger.warning("⚠️  Duplicate check: Empty input embedding")
#             return False, None, 0.0
        
#         if KNOWN_FACE_MATRIX is None or not KNOWN_FACE_IDS:
#             logger.warning(f"⚠️  Duplicate check: Cache empty (matrix={KNOWN_FACE_MATRIX is None}, ids={len(KNOWN_FACE_IDS)})")
#             return False, None, 0.0
        
#         # Validate cache integrity
#         if KNOWN_FACE_MATRIX.shape[0] != len(KNOWN_FACE_IDS):
#             logger.error(f"❌ CACHE CORRUPTION: matrix rows={KNOWN_FACE_MATRIX.shape[0]} but {len(KNOWN_FACE_IDS)} IDs!")
#             return False, None, 0.0
        
#         # Normalize input embedding
#         input_norm = np.linalg.norm(embedding)
#         if input_norm == 0:
#             logger.error("❌ Duplicate check: Input embedding has zero norm!")
#             return False, None, 0.0
        
#         embedding = embedding / input_norm
        
#         # Dimension check
#         if KNOWN_FACE_MATRIX.shape[1] != embedding.shape[0]:
#             logger.error(
#                 f"❌ Dimension mismatch: cache expects {KNOWN_FACE_MATRIX.shape[1]} "
#                 f"dimensions but got {embedding.shape[0]}"
#             )
#             return False, None, 0.0
        
#         # Compare against all cached faces
#         scores = np.dot(KNOWN_FACE_MATRIX, embedding)
#         idx = int(np.argmax(scores))
#         best_score = float(scores[idx])
#         best_id = KNOWN_FACE_IDS[idx]


        
#         # OLD:
#         # logger.info(
#         #     f"🔍 DUPLICATE CHECK: "
#         #     f"input_norm={input_norm:.4f}, cache_size={len(KNOWN_FACE_IDS)}, "
#         #     f"best_match={best_id}, similarity={best_score:.4f}, threshold={DUPLICATE_THRESHOLD}"
#         # )


#         logger.info(
#             f"🔍 DUPLICATE CHECK: "
#             f"input_norm={input_norm:.4f}, cache_size={len(KNOWN_FACE_IDS)}, "
#             f"best_match={best_id}, similarity={best_score:.4f}, threshold={effective_threshold:.2f}"
#         )
        
#         # OLD:
#         # if best_score >= DUPLICATE_THRESHOLD:
#         #     logger.info(
#         #         f"✅ DUPLICATE DETECTED: {best_id} "
#         #         f"(similarity={best_score:.3f} >= {DUPLICATE_THRESHOLD})"
#         #     )
#         #     return True, best_id, best_score


#         if best_score >= effective_threshold:
#             logger.info(
#                 f"✅ DUPLICATE DETECTED: {best_id} "
#                 f"(similarity={best_score:.3f} >= {effective_threshold:.2f})"
#             )
#             return True, best_id, best_score
        
#         if best_score > 0.30:
#             logger.debug(f"ℹ️  Near match: {best_id} (similarity={best_score:.3f})")
        
#         return False, None, best_score


# def get_device_aware_duplicate_threshold(sess: Optional[Dict]) -> float:
#     """
#     Use a stricter duplicate threshold for portable cameras and softer optics.
#     This keeps registration stable across desktop, mobile, and tablet cameras
#     without changing the liveness or spoof engines.
#     """
#     threshold = max(DUPLICATE_THRESHOLD, STRICT_THRESHOLD)

#     if not sess:
#         return threshold

#     device = str(sess.get('portable_client', sess.get('device', 'desktop'))).lower()
#     camera_profile = str(sess.get('camera_profile', 'normal')).lower()
#     face_ratio = float(sess.get('last_face_ratio', 0.0))

#     if device in ('mobile', 'tablet'):
#         threshold = max(threshold, PORTABLE_DUPLICATE_THRESHOLD)

#     if camera_profile in ('low_light', 'low_quality'):
#         threshold += LOW_QUALITY_DUPLICATE_BONUS
#     elif camera_profile == 'over_sharp':
#         threshold += 0.02

#     if bool(sess.get('far_face')) or face_ratio < 0.10:
#         threshold += FAR_FACE_DUPLICATE_BONUS

#     lighting = (sess.get("lighting_state") or {}).get("condition", "")

#     if lighting in ("very_bright", "overexposed"):
#         threshold -= 0.04 # small fix

#     return min(threshold, 0.68)


# def load_stored_faces(sess: Dict):
#     global CACHE_TIMESTAMP
#     with CACHE_LOCK:
#         sess['stored_faces']  = list(KNOWN_FACE_CACHE)
#         sess['stored_ids']    = list(KNOWN_FACE_IDS)
#         sess['stored_matrix'] = None if KNOWN_FACE_MATRIX is None else KNOWN_FACE_MATRIX.copy()
#         sess['cache_timestamp'] = CACHE_TIMESTAMP
#     logger.info(f"📋 Loaded {len(sess['stored_ids'])} faces into session for duplicate checking")


# def has_registration_spoof_risk(sess: Dict) -> bool:
#     for key in ('photo_streak','screen_streak','replay_streak',
#                 'distance_photo_streak','phone_visible_photo_streak',
#                 'zoom_photo_streak','phone_motion_photo_streak',
#                 'low_light_photo_streak','low_light_rigid_phone_streak',
#                 'low_light_video_streak'):
#         if int(sess.get(key, 0)) >= 2:
#             return True
#     if int(sess.get('raw_photo_streak', 0)) >= 3: return True
#     if int(sess.get('screen_hits', 0))  >= 2:     return True
#     if int(sess.get('replay_hits', 0))  >= 2:     return True
#     return False


# def has_login_spoof_risk(sess: Dict) -> bool:
#     replay_score    = float((sess.get('last_replay_result') or {}).get('score', 0.0))
#     replay_is_true  = bool((sess.get('last_replay_result') or {}).get('is_replay', False))
#     screen_is_true  = bool((sess.get('last_screen_result') or {}).get('is_screen', False))
#     blink_count     = int(sess.get('blink_count', 0))
#     face_ratio      = float(sess.get('last_face_ratio', 0.0))
#     replay_hits     = int(sess.get('replay_hits', 0))
#     replay_streak   = int(sess.get('replay_streak', 0))
#     screen_hits     = int(sess.get('screen_hits', 0))
#     ll_video_streak = int(sess.get('low_light_video_streak', 0))
#     loop_hits       = int(sess.get('loop_hits', 0))

#     repeat_hist = list(sess.get('repeat_hamming_hist', []))
#     repeat_hits = sum(1 for h in repeat_hist if float(h) < 0.020) if repeat_hist else 0

#     if loop_hits >= 2:                                        return True
#     if repeat_hits >= 3 and replay_score >= 45:               return True
#     if (blink_count == 0 and (
#             (replay_is_true and replay_streak >= 1 and replay_score >= 45) or
#             (replay_hits >= 1 and replay_score >= 55) or
#             (ll_video_streak >= 1 and replay_score >= 35) or
#             (screen_is_true and screen_hits >= 1 and replay_score >= 35))):
#         return True
#     if face_ratio >= 0.20:
#         if (replay_score >= 30 and
#                 (replay_is_true or replay_hits>=1 or replay_streak>=1 or loop_hits>=1 or repeat_hits>=2 or screen_is_true)):
#             return True
#         if blink_count == 0 and replay_score >= 25 and (replay_hits >= 1 or screen_hits >= 1):
#             return True
#     return False


# # --------------------------------------------------
# # ROUTES — PAGES
# # --------------------------------------------------

# @app.route("/")
# def home():             return render_template("register.html")

# @app.route("/register")
# def register_page():    return render_template("register.html")

# @app.route("/embed/camera")
# def embed_camera():     return render_template("embed_camera.html")

# @app.route("/login")
# def login_page():       return render_template("login.html")


# # --------------------------------------------------
# # ROUTES — API INIT
# # --------------------------------------------------

# @app.route("/faceapi/api/init_register", methods=["POST"])
# def init_register():
#     try:
#         cid = request.json.get("client_id")
#         if not cid:
#             return jsonify(success=False, error="No client ID"), 400
        
#         logger.info(f"\n{'='*70}")
#         logger.info(f"🔐 REGISTRATION INIT for client {cid}")
#         logger.info(f"{'='*70}")
        
#         with get_session_lock(cid):
#             session_data[cid] = reset_session_data()
#             session_data[cid]['in_progress'] = True
#             session_data[cid]['type']        = 'register'
            
#             # Load stored faces for duplicate checking
#             load_stored_faces(session_data[cid])
            
#             stored_count = len(session_data[cid]['stored_ids'])
        
#         logger.info(
#             f"✅ Registration session initialized:\n"
#             f"   Client: {cid}\n"
#             f"   Cache size: {stored_count} registered users\n"
#             f"   Duplicate detection: {'READY' if stored_count > 0 else 'N/A (empty cache)'}"
#         )
#         logger.info(f"{'='*70}\n")
        
#         return jsonify(success=True)
#     except Exception as e:
#         logger.error(f"❌ Init register error: {e}", exc_info=True)
#         return jsonify(success=False, error=str(e)), 500


# @app.route("/faceapi/api/init_login", methods=["POST"])
# def init_login():
#     try:
#         cid = request.json.get("client_id")
#         if not cid:
#             return jsonify(success=False, error="No client ID"), 400
#         with get_session_lock(cid):
#             session_data[cid] = reset_session_data()
#             session_data[cid]['in_progress'] = True
#             session_data[cid]['type']        = 'login'
#             load_stored_faces(session_data[cid])
#         logger.info(
#             f"🔍 Login initialized for client {cid} "
#             f"({len(session_data[cid]['stored_ids'])} registered users)"
#         )
#         return jsonify(success=True)
#     except Exception as e:
#         logger.error(f"Init login error: {e}", exc_info=True)
#         return jsonify(success=False, error=str(e)), 500




# # def adjust_config_for_device(sess):
# #     if sess.get("device") == "mobile":
# #         Config.MIN_BRIGHTNESS = 5
# #         Config.SIDE_DIFF_THR = 70.0
# #         Config.BACKLIGHT_THR = 35.0
# #         Config.MIN_FACE_SIZE = 60

# #         # Relax spoof detection

# #         Config.PHOTO_SCORE_THR = 65
# #         Config.SCREEN_SCORE_THR = 65

# #         # Motion tolerance
# #         Config.MIN_MOTION_THR = 0.0005
# # --------------------------------------------------
# # ROUTES — MAIN FRAME PROCESSOR
# # --------------------------------------------------





# @app.route("/faceapi/api/process_frame", methods=["POST"])
# def process_frame():
#     cleanup_idle_sessions()

#     cid  = "unknown"
#     lock = None
#     # sess["device"] = data.get("device", "desktop")
#     try:
#         data       = request.get_json(silent=True) or {}
#         cid        = data.get("client_id", "unknown")
#         frame_data = data.get("frame")

#         sess = session_data.get(cid)
#         if not sess or not sess.get('in_progress', False):
#             return jsonify(success=True, stop_sending=True)

#         # OLD:
#         # sess["device"] = data.get("device", "desktop")
#         #
#         # if sess.get("device") == "mobile":
#         #     sess["mode"] = "mobile"
#         #
#         # else:
#         #     sess["mode"] = "desktop"







#         client_device = str(data.get("device", "desktop")).lower()
#         sess["portable_client"] = client_device

#         if client_device in ("mobile", "tablet"):
#             sess["device"] = "mobile"
#             sess["mode"] = "mobile"
#         else:
#             sess["device"] = "desktop"
#             sess["mode"] = "desktop"
            

#         logger.info(f" Device detected: {sess['device']}")

#         sess['last_seen'] = time.time()

#         lock = get_session_lock(cid)
#         if not lock.acquire(blocking=False):
#             return jsonify(success=True, message="Processing...")

#         try:
#             sess = session_data.get(cid)
#             if not sess or not sess['in_progress']:
#                 return jsonify(success=True, stop_sending=True)

#             frame = decode_frame(frame_data)
#             if frame is None:
#                 return jsonify(success=True, message="Invalid frame")

#             if sess['first_frame_time'] is None:
#                 sess['first_frame_time'] = time.time()
#                 logger.info(f"▶️ First frame received for {cid}")

#             face_crop, metadata = detect_face(frame, sess)


#             if metadata is None:
#                 return jsonify({"status": "No "})

#             face_ratio = metadata.get("face_ratio", 0)
            
#             sess["last_face_ratio"] = face_ratio

#             # Distance-based adjust

#             if face_ratio > 0.08:
#                 sess["far_face"] = True
#             else:
#                 sess["far_face"] = False    

#             if face_crop is None or metadata is None:
#                 return jsonify(success=True, message="No face detected")
            
#             from face_embedder import normalize_lighting_advanced
#             # face_crop = normalize_lighting_advanced(face_crop)

#             face_crop = cv2.resize(face_crop, (224, 224))

#             from face_auth import analyze_lighting, enhance_for_lighting

#             cond = analyze_lighting(face_crop, sess)
#             face_crop = enhance_for_lighting(face_crop, cond)


#             if "prev_frame" in sess:
#                 prev = sess["prev_frame"]

#                 if prev.shape == face_crop.shape:
#                     face_crop = cv2.resize(face_crop, (prev.shape[1], prev.shape[0]))
                    
#                 diff = np.mean(cv2.absdiff(sess["prev_frame"], face_crop))

#                 if diff < 1.5:
#                     sess["low_motion_frames"] = sess.get("low_motion_frames", 0) + 1

#                 else: 
#                     sess["low_motion_frames"] = 0

            
#             sess["prev_frame"] = face_crop

#             # Reject replay/static frames

#             if sess.get("low_motion_frames", 0) > 10:
#                 sess["in_progress"] = False

#                 return jsonify(
#                     success=True,
#                     message="Possible replay attack detected",
#                     stop_sending=True,
#                     final=True
#                 )
            
#             sess['last_face_ratio'] = float(metadata.get('face_ratio', 0.0))

#             too_close = sess['last_face_ratio'] >= TOO_CLOSE_FACE_RATIO
#             sess['too_close_streak'] = (sess.get('too_close_streak', 0) + 1) if too_close else 0
#             if sess['too_close_streak'] >= TOO_CLOSE_STREAK_LIMIT:
#                 sess['in_progress'] = False
#                 logger.warning(
#                     f"Too-close block for {cid}: "
#                     f"face_ratio={sess['last_face_ratio']:.3f}"
#                 )
#                 return jsonify(
#                     success=True,
#                     message="Too close to camera - move back",
#                     stop_sending=True, final=True
#                 )

#             from face_auth import detect_camera_profile

#             profile = detect_camera_profile(face_crop)
#             sess["camera_profile"] = profile

#             #Adjust behavior

#             if profile == "low_light":
#                 sess["low_light_mode"] = True
            
#             elif profile == "overexposed":
#                 sess["bright_mode"] = True

#             elif profile == "over_sharp":
#                 sess["relax_spoof"] = True


#             # adjust_config_for_device(sess)

#             is_live, status = check_liveness_production(face_crop, metadata, sess, frame)

#             if sess.get('frame_count', 0) % 30 == 0:
#                 try:
#                     ps = get_performance_stats(sess)
#                     if ps:
#                         logger.info(
#                             f"📊 Performance [{cid}]: "
#                             f"FPS={ps.get('fps',0):.1f}, "
#                             f"Processing={ps.get('processing_fps',0):.1f}, "
#                             f"Mode={ps.get('hardware_mode','unknown')}"
#                         )
#                 except Exception as e:
#                     logger.debug(f"Stats error: {e}")

#             terminal_errors = [
#                 "timeout", "screen detected", "photo detected", "photo:",
#                 "fake", "spoof", "video replay", "unable to verify",
#                 "2d image", "very dark", "proper light", "no valid face",
#             ]
#             is_terminal = any(t in status.lower() for t in terminal_errors)
            

#             if is_terminal or sess.get('spoof_detected', False):
#                 sess['in_progress']   = False
#                 sess['spoof_detected'] = True
#                 logger.warning(f"🚫 Spoof/Terminal for {cid}: {status}")
#                 return jsonify(
#                     success=True, message=status, error=status,
#                     stop_sending=True, final=True
#                 )

#             if not is_live:
#                 return jsonify(success=True, message=status)

#             # =================================================================
#             # LIVENESS PASSED
#             # =================================================================

#             if sess.get('liveness_complete_time') is None:
#                 sess['liveness_complete_time'] = time.time()
#                 dur = sess['liveness_complete_time'] - sess['first_frame_time']
#                 logger.info(f"✅ Liveness passed for {cid} in {dur:.2f}s")

#             if not should_recompute_embedding(cid):
#                 return jsonify(success=True, message="Finalizing...")

#             face_for_embedding = face_crop

#             last_physics = sess.get('last_physics')
#             if last_physics and last_physics.get('all_landmarks'):
#                 try:
#                     lm                = last_physics['all_landmarks']
#                     bx, by, bw_, bh_  = metadata['bbox']

#                     left_eye = (
#                         ((lm[33].x  + lm[133].x) / 2.0) * bw_ + bx,
#                         ((lm[33].y  + lm[133].y) / 2.0) * bh_ + by,
#                     )
#                     right_eye = (
#                         ((lm[362].x + lm[263].x) / 2.0) * bw_ + bx,
#                         ((lm[362].y + lm[263].y) / 2.0) * bh_ + by,
#                     )

#                     aligned = align_face_for_arcface(frame, left_eye, right_eye)
                    
#                     if aligned is not None:
#                         face_for_embedding = aligned
#                 except Exception as align_err:
#                     logger.warning(f"Alignment failed for {cid}: {align_err} — using raw crop")

#             embedding, ok = extract_embedding_robust(face_for_embedding, normalize=True)

#             if not ok or embedding is None:
#                 sess['embedding_attempts'] += 1
#                 if sess['embedding_attempts'] > 12:
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="Face unclear - Try again",
#                         stop_sending=True, final=True
#                     )
#                 return jsonify(success=True, message="Processing face...")

#             # Validate embedding quality
#             emb_norm = float(np.linalg.norm(embedding))
#             emb_var  = float(np.var(embedding))
#             logger.debug(f"Embedding quality: norm={emb_norm:.4f}, var={emb_var:.6f}")
            
#             if emb_norm < _EMB_MIN_NORM or emb_var < _EMB_MIN_VAR:
#                 sess['embedding_attempts'] += 1
#                 if sess['embedding_attempts'] > 12:
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="Face unclear - Try again",
#                         stop_sending=True, final=True
#                     )
#                 return jsonify(success=True, message="Processing face...")

#             # ==================================================================
#             # LOGIN
#             # ==================================================================

#             if sess['type'] == 'login':
#                 stored_ids    = sess.get('stored_ids', [])
#                 stored_matrix = sess.get('stored_matrix')
#                 if not stored_ids or stored_matrix is None:
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="No users registered",
#                         stop_sending=True, final=True
#                     )

#                 scores     = np.dot(stored_matrix, embedding)
#                 best_idx   = int(np.argmax(scores))
#                 best_score = float(scores[best_idx])
#                 best_id    = stored_ids[best_idx]

#                 if has_login_spoof_risk(sess) or has_registration_spoof_risk(sess):
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="Spoof suspected - show live face",
#                         stop_sending=True, final=True
#                     )

#                 if sess.get("force_new_id", False):
#                     sess['in_progress'] = False
#                     sess["force_new_id"] = False
#                     logger.warning(f"Login rejected for {cid}: High spoof risk detected")
#                     return jsonify(
#                         success=True, message="Verification failed - show live face",
#                         stop_sending=True, final=True
#                     )

#                 if best_score >= STRICT_THRESHOLD:
#                     sess['in_progress'] = False
#                     total_time = time.time() - sess['start_time']
#                     logger.info(
#                         f"LOGIN SUCCESS: {cid} -> {best_id} "
#                         f"(confidence={best_score:.3f}, time={total_time:.2f}s)"
#                     )
#                     return jsonify(
#                         success=True, message="recognized",
#                         face_id=best_id, confidence=float(best_score),
#                         stop_sending=True, final=True
#                     )

#                 return jsonify(success=True, message=f"Verifying... {int(best_score * 100)}%")

#             # ==================================================================
#             # REGISTER
#             # ==================================================================

#             if has_registration_spoof_risk(sess):
#                 sess['in_progress'] = False
#                 return jsonify(
#                     success=True, message="Photo/Screen suspected - Registration blocked",
#                     stop_sending=True, final=True
#                 )

#             if sess.get("force_new_id", False):
#                 sess['in_progress'] = False
#                 sess["force_new_id"] = False
#                 logger.warning(f"Registration rejected for {cid}: High spoof risk detected")
#                 return jsonify(
#                     success=True, message="Liveness verification failed - try again",
#                     stop_sending=True, final=True
#                 )

#             sess['collected_embeddings'].append(embedding)
#             count = len(sess['collected_embeddings'])
#             logger.debug(f"Registration progress: {count}/{MAX_REGISTRATION_FRAMES}")

#             if count >= MAX_REGISTRATION_FRAMES:
#                 avg    = np.mean(sess['collected_embeddings'], axis=0)
#                 avg   /= np.linalg.norm(avg)
#                 duplicate_threshold = get_device_aware_duplicate_threshold(sess)

#                 # OLD:
#                 # is_dup, dup_id, sim = check_for_duplicate_vectorized(embedding)
#                 #
#                 # if is_dup:
#                 #     sess['in_progress'] = False
#                 #     logger.info(f"✅ DUPLICATE DETECTED: {cid} -> {dup_id} (similarity={sim:.3f})")
#                 #     return jsonify(
#                 #         success=True, message="User already exists",
#                 #         face_id=dup_id, confidence=float(sim),
#                 #         stop_sending=True, final=True
#                 #     )
#                 #
#                 # New flow:
#                 # Confirm duplicate only after averaging the captured registration
#                 # embeddings. Mobile and tablet cameras can produce noisier single
#                 # frames, so delaying this decision avoids false "same person"
#                 # matches for different users.
#                 is_dup, dup_id, sim = check_for_duplicate_vectorized(avg, threshold=duplicate_threshold)

#                 if is_dup:
#                     sess['in_progress'] = False
#                     logger.info(
#                         f"✅ DUPLICATE DETECTED: {cid} -> {dup_id} "
#                         f"(similarity={sim:.3f}, threshold={duplicate_threshold:.2f}, "
#                         f"device={sess.get('portable_client', sess.get('device'))}, "
#                         f"profile={sess.get('camera_profile', 'normal')})"
#                     )
#                     return jsonify(
#                         success=True, message="User already exists",
#                         face_id=dup_id, confidence=float(sim),
#                         stop_sending=True, final=True
#                     )

#                 new_id = generate_simple_face_id()
                
#                 # Save to database
#                 logger.info(f"💾 Saving to database: face_id={new_id}")
#                 insert_users(new_id, avg.astype(np.float32).tobytes())
                
#                 # Add to cache
#                 logger.info(f"📦 Adding to cache: face_id={new_id}")
#                 add_to_face_cache(new_id, avg)
                
#                 sess['in_progress'] = False
#                 total_time = time.time() - sess['start_time']
#                 logger.info(
#                     f"✅ REGISTRATION SUCCESS: {cid} -> {new_id} "
#                     f"(time={total_time:.2f}s, embeddings={count})"
#                 )
#                 return jsonify(
#                     success=True, message="registered",
#                     face_id=new_id, stop_sending=True, final=True
#                 )

#             return jsonify(success=True, message=f"Capturing... {count}/{MAX_REGISTRATION_FRAMES}")

#         finally:
#             if lock and lock.locked():
#                 lock.release()

#     except Exception as e:
#         logger.error(f"❌ Frame processing error for {cid}: {e}", exc_info=True)
#         if lock:
#             try:
#                 lock.release()
#             except Exception:
#                 pass
#         return jsonify(success=False, message=f"Error: {str(e)}")


# # --------------------------------------------------
# # ROUTES — UTILITIES
# # --------------------------------------------------

# @app.route("/api/stats", methods=["GET"])
# def get_stats():
#     try:
#         with CACHE_LOCK:
#             total_users = len(KNOWN_FACE_CACHE)
#         active_sessions = sum(1 for s in session_data.values() if s.get('in_progress', False))
#         return jsonify({
#             "success": True,
#             "total_users": total_users,
#             "active_sessions": active_sessions,
#             "session_count": len(session_data),
#             "thresholds": {"strict": STRICT_THRESHOLD, "duplicate": DUPLICATE_THRESHOLD},
#         })
#     except Exception as e:
#         logger.error(f"Stats error: {e}")
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/debug/cache-info", methods=["GET"])
# def debug_cache_info():
#     """
#     Debug endpoint to check cache status.
#     """
#     try:
#         with CACHE_LOCK:
#             cache_info = {
#                 "cache_exists": KNOWN_FACE_MATRIX is not None,
#                 "total_faces": len(KNOWN_FACE_CACHE),
#                 "face_ids": list(KNOWN_FACE_IDS),
#                 "matrix_shape": KNOWN_FACE_MATRIX.shape if KNOWN_FACE_MATRIX is not None else None,
#                 "cache_timestamp": CACHE_TIMESTAMP,
#                 "cache_age_seconds": round(time.time() - CACHE_TIMESTAMP, 2) if CACHE_TIMESTAMP > 0 else 0,
#             }
        
#         logger.info(f"Cache info requested: {cache_info}")
        
#         return jsonify({
#             "success": True,
#             "cache": cache_info
#         })
#     except Exception as e:
#         logger.error(f"Debug cache info error: {e}")
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/debug/test-duplicate/<face_id>", methods=["GET"])
# def debug_test_duplicate(face_id):
#     """
#     Debug endpoint to test duplicate detection.
#     """
#     try:
#         with CACHE_LOCK:
#             if face_id not in KNOWN_FACE_IDS:
#                 return jsonify({
#                     "success": False,
#                     "error": f"Face ID '{face_id}' not found",
#                     "available_ids": list(KNOWN_FACE_IDS)
#                 }), 404
            
#             idx = KNOWN_FACE_IDS.index(face_id)
#             target_embedding = KNOWN_FACE_CACHE[idx][1]
            
#             # Test duplicate detection
#             is_dup, dup_id, sim = check_for_duplicate_vectorized(target_embedding)
            
#             # Get all scores
#             scores = np.dot(KNOWN_FACE_MATRIX, target_embedding)
#             all_scores = [
#                 {
#                     "face_id": fid,
#                     "similarity": float(scores[i]),
#                     "is_duplicate": float(scores[i]) >= DUPLICATE_THRESHOLD
#                 }
#                 for i, fid in enumerate(KNOWN_FACE_IDS)
#             ]
#             all_scores = sorted(all_scores, key=lambda x: x['similarity'], reverse=True)
        
#         return jsonify({
#             "success": True,
#             "face_id": face_id,
#             "duplicate_detected": is_dup,
#             "duplicate_match": dup_id,
#             "best_similarity": float(sim),
#             "threshold": DUPLICATE_THRESHOLD,
#             "all_matches": all_scores
#         })
#     except Exception as e:
#         logger.error(f"Debug duplicate test error: {e}")
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/api/cache-refresh", methods=["POST"])
# def cache_refresh():
#     """
#     Manually refresh the cache from database.
#     """
#     try:
#         logger.info("📦 Manual cache refresh requested...")
#         initialize_face_cache()
        
#         with CACHE_LOCK:
#             total = len(KNOWN_FACE_CACHE)
        
#         return jsonify({
#             "success": True,
#             "message": f"Cache refreshed with {total} faces",
#             "total_faces": total
#         })
#     except Exception as e:
#         logger.error(f"Cache refresh error: {e}", exc_info=True)
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/faceapi/api/cleanup", methods=["POST"])
# def cleanup_idle_sessions():
#     """Remove sessions that have stopped sending frames (idle > 60 s)."""
#     now       = time.time()
#     to_delete = [
#         cid for cid, sess in session_data.items()
#         if now - sess.get('last_seen', now) > 60
#     ]
#     for cid in to_delete:
#         session_data.pop(cid, None)
#         session_locks.pop(cid, None)
#     if to_delete:
#         logger.info(f"🧹 Removed {len(to_delete)} idle session(s)")
#     return jsonify({"success": True, "removed": len(to_delete)})


# # --------------------------------------------------
# # ENTRY POINT
# # --------------------------------------------------

# if __name__ == "__main__":
#     logger.info("=" * 70)
#     logger.info("🚀 STARTING FLASK FACE AUTH SYSTEM")
#     logger.info("=" * 70)
    
#     logger.info("\n📦 INITIALIZING FACE CACHE FROM DATABASE...")
#     initialize_face_cache()
    
#     # Verify cache
#     with CACHE_LOCK:
#         loaded_count = len(KNOWN_FACE_CACHE)
#         has_matrix = KNOWN_FACE_MATRIX is not None
    
#     logger.info("\n" + "=" * 70)
#     logger.info("✅ STARTUP VERIFICATION")
#     logger.info("=" * 70)
    
#     if loaded_count > 0:
#         logger.info(f"✅ Cache loaded: {loaded_count} faces")
#         logger.info(f"✅ Duplicate detection: READY")
#         logger.info(f"✅ Matrix shape: {KNOWN_FACE_MATRIX.shape}")
#     else:
#         logger.warning(f"⚠️  Cache is EMPTY - first registration will create new ID")
#         logger.warning(f"⚠️  Duplicate detection: Will be available after first registration")
    
#     logger.info(f"\n✅ Configuration:")
#     logger.info(f"   Duplicate threshold: {DUPLICATE_THRESHOLD}")
#     logger.info(f"   Strict threshold: {STRICT_THRESHOLD}")
#     logger.info(f"   Max registration frames: {MAX_REGISTRATION_FRAMES}")
    
#     logger.info(f"\n🔗 DEBUG ENDPOINTS:")
#     logger.info(f"   GET  /debug/cache-info           → Check cache contents")
#     logger.info(f"   GET  /debug/test-duplicate/<id>  → Test duplicate detection")
#     logger.info(f"   POST /api/cache-refresh          → Refresh cache from DB")
#     logger.info(f"   GET  /api/stats                  → System statistics")
    
#     logger.info("\n" + "=" * 70)
#     logger.info("✅ SYSTEM READY - Listening on 0.0.0.0:5000")
#     logger.info("=" * 70 + "\n")
    
#     app.run(host="0.0.0.0", port=5000, threaded=True, debug=False)




# This is the last attempt that I am trying to implement face project this is vesion 2.25 ++


# from flask import Flask, render_template, jsonify, request
# from flask_cors import CORS
# from db import insert_users, get_all_face_embeddings, create_tables
# from face_embedder import extract_embedding_robust
# from face_auth import (
#     Config,
#     detect_face,
#     check_liveness_production,
#     get_performance_stats,
#     align_face_for_arcface,
# )
# import base64
# import numpy as np
# import cv2
# import time
# import logging
# import threading
# from typing import Dict, Optional
# from collections import deque

# # --------------------------------------------------
# # LOGGING SETUP
# # --------------------------------------------------
# logging.basicConfig(
#     level=logging.DEBUG,  # Set to DEBUG for comprehensive logging
#     format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
# )
# logger = logging.getLogger(__name__)

# # --------------------------------------------------
# # FLASK APP SETUP
# # --------------------------------------------------
# app = Flask(__name__)
# app.secret_key = "system_secure_key_x"
# CORS(app)

# create_tables()



# # --------------------------------------------------
# # CONFIGURATION
# # --------------------------------------------------
# LAST_EMBEDDING    = {}
# EMBEDDING_COOLDOWN = 0.25
# STRICT_THRESHOLD  = 0.52
# DUPLICATE_THRESHOLD = 0.40
# PORTABLE_DUPLICATE_THRESHOLD = 0.58
# LOW_QUALITY_DUPLICATE_BONUS = 0.03
# FAR_FACE_DUPLICATE_BONUS = 0.02
# # MAX_REGISTRATION_FRAMES = 2
# MAX_REGISTRATION_FRAMES = 4
# TOO_CLOSE_FACE_RATIO  = 0.26
# TOO_CLOSE_STREAK_LIMIT = 2

# KNOWN_FACE_CACHE  = []
# KNOWN_FACE_IDS    = []
# KNOWN_FACE_MATRIX = None
# CACHE_LOCK        = threading.Lock()
# CACHE_TIMESTAMP   = 0.0
# session_data: Dict[str, Dict] = {}
# session_locks: Dict[str, threading.Lock] = {}
# _session_locks_guard = threading.Lock()
# _id_counter = 0
# _id_lock    = threading.Lock()

# SESSION_TIMEOUT       = 45
# QUALITY_FAIL_THRESHOLD = 25

# _EMB_MIN_NORM = 0.50   
# _EMB_MIN_VAR  = 2e-4


# # --------------------------------------------------
# # HELPER FUNCTIONS
# # --------------------------------------------------

# def generate_simple_face_id() -> str:
#     global _id_counter
#     with _id_lock:
#         _id_counter += 1
#         return f"{int(time.time()*1000)}{_id_counter:04d}"


# def get_session_lock(client_id: str) -> threading.Lock:
#     with _session_locks_guard:
#         if client_id not in session_locks:
#             session_locks[client_id] = threading.Lock()
#         return session_locks[client_id]


# def reset_session_data() -> Dict:
#     from face_auth import Config
    
#     return {
#         'in_progress':          False,
#         'type':                 None,
#         'final_response_sent':  False,
#         'collected_embeddings': [],
#         'stored_faces':         [],
#         'stored_ids':           [],
#         'stored_matrix':        None,
#         'liveness_passed':      False,
#         'liveness_start':       None,
#         'frame_count':          0,
#         'processed_frame_count': 0,
#         'embedding_attempts':   0,
#         'start_time':           time.time(),
#         'spoof_detected':       False,
#         'first_frame_time':     None,
#         'liveness_complete_time': None,
#         'bad_quality_count':    0,
#         'last_success_time':    None,
#         'last_seen':            time.time(),
#         'blink_state':          'open',
#         'blink_cnt':            0,
#         'blink_frm':            0,
#         'ai_h':                 deque(maxlen=Config.AI_HIST_LEN),
#         'last_physics':         None,
#         'too_close_streak':     0,
#         'spoof_risk_level':     0,
#         'force_new_id':         False,
#     }


# def decode_frame(frame_data: str) -> Optional[np.ndarray]:
#     try:
#         if not frame_data:
#             return None
#         if ',' in frame_data:
#             frame_data = frame_data.split(',')[1]
#         nparr = np.frombuffer(base64.b64decode(frame_data), np.uint8)
#         frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
#         if frame is None:
#             return None
        
        
#         # if max(frame.shape[:2]) > 800:
#         #     scale = 640 / max(frame.shape[:2])
#         #     frame = cv2.resize(frame, None, fx=scale, fy=scale)

#         h, w = frame.shape[:2]

#         # if w > 800:
#         if w > 800:
#             scale = 800 / w
#             frame = cv2.resize(frame, (int(w * scale), int(h * scale  )))
#         return frame
#     except Exception as e:
#         logger.error(f"Frame decode error: {e}")
#         return None


# def should_recompute_embedding(client_id: str) -> bool:
#     now  = time.time()
#     last = LAST_EMBEDDING.get(client_id, 0)
#     if now - last >= EMBEDDING_COOLDOWN:
#         LAST_EMBEDDING[client_id] = now
#         return True
#     return False


# # --------------------------------------------------
# # CACHE MANAGEMENT
# # --------------------------------------------------

# def initialize_face_cache():
#     """
#     Initialize face cache from database with comprehensive logging and validation.
#     """
#     global KNOWN_FACE_CACHE, KNOWN_FACE_IDS, KNOWN_FACE_MATRIX, CACHE_TIMESTAMP
#     with CACHE_LOCK:
#         logger.info("=" * 70)
#         logger.info("🔄 CACHE INITIALIZATION STARTED")
#         logger.info("=" * 70)
        
#         KNOWN_FACE_CACHE  = []
#         KNOWN_FACE_IDS    = []
#         KNOWN_FACE_MATRIX = None
#         CACHE_TIMESTAMP   = time.time()

#         try:
#             users = get_all_face_embeddings()
#             logger.info(f"📊 Database query returned {len(users) if users else 0} faces")
            
#             if not users or len(users) == 0:
#                 logger.warning("⚠️  No faces found in database - empty cache initialized")
#             else:
#                 for idx, (fid, emb_bytes) in enumerate(users):
#                     try:
#                         # Validate embedding bytes
#                         if not emb_bytes or len(emb_bytes) == 0:
#                             logger.error(f"❌ Face {fid}: Empty embedding bytes - skipped!")
#                             continue
                        
#                         # Reconstruct embedding from bytes
#                         emb = np.frombuffer(emb_bytes, dtype=np.float32)
#                         original_norm = float(np.linalg.norm(emb))
                        
#                         if original_norm == 0:
#                             logger.error(f"❌ Face {fid}: Zero-norm embedding - skipped!")
#                             continue
                        
#                         # Normalize
#                         emb = emb / original_norm
                        
#                         KNOWN_FACE_CACHE.append((fid, emb))
#                         KNOWN_FACE_IDS.append(fid)
                        
#                         logger.info(
#                             f"✅ Loaded: face_id={fid}, "
#                             f"embedding_shape={emb.shape}, original_norm={original_norm:.4f}"
#                         )
#                     except Exception as e:
#                         logger.error(f"❌ Error loading face {fid}: {e}")
#                         continue

#                 if KNOWN_FACE_CACHE:
#                     KNOWN_FACE_MATRIX = np.stack([e for _, e in KNOWN_FACE_CACHE]).astype(np.float32)
#                     logger.info(
#                         f"✅ Cache matrix built: "
#                         f"shape={KNOWN_FACE_MATRIX.shape}, faces={len(KNOWN_FACE_CACHE)}"
#                     )
            
#             logger.info("=" * 70)
#             logger.info(f"✅ CACHE INITIALIZATION COMPLETE - {len(KNOWN_FACE_CACHE)} faces ready")
#             logger.info("=" * 70)
            
#         except Exception as e:
#             logger.error(f"❌ CRITICAL: Cache initialization failed: {e}", exc_info=True)
#             raise


# def add_to_face_cache(face_id: str, embedding: np.ndarray):
#     global KNOWN_FACE_MATRIX, CACHE_TIMESTAMP
#     with CACHE_LOCK:
#         n = np.linalg.norm(embedding)
#         if n > 0:
#             embedding = embedding / n
#         KNOWN_FACE_CACHE.append((face_id, embedding))
#         KNOWN_FACE_IDS.append(face_id)
#         row = embedding.astype(np.float32)
#         KNOWN_FACE_MATRIX = (
#             np.expand_dims(row, axis=0)
#             if KNOWN_FACE_MATRIX is None
#             else np.vstack((KNOWN_FACE_MATRIX, row))
#         )
#         CACHE_TIMESTAMP = time.time()
#         logger.info(
#             f"✅ Added to cache: face_id={face_id}, "
#             f"total_faces={len(KNOWN_FACE_CACHE)}, matrix_shape={KNOWN_FACE_MATRIX.shape}"
#         )


# def check_for_duplicate_vectorized(embedding: np.ndarray, threshold: Optional[float] = None):
#     """
#     Check for duplicate with validation and logging.
#     """
#     effective_threshold = float(DUPLICATE_THRESHOLD if threshold is None else threshold)

#     with CACHE_LOCK:
#         # Validate input
#         if embedding is None or embedding.size == 0:
#             logger.warning("⚠️  Duplicate check: Empty input embedding")
#             return False, None, 0.0
        
#         if KNOWN_FACE_MATRIX is None or not KNOWN_FACE_IDS:
#             logger.warning(f"⚠️  Duplicate check: Cache empty (matrix={KNOWN_FACE_MATRIX is None}, ids={len(KNOWN_FACE_IDS)})")
#             return False, None, 0.0
        
#         # Validate cache integrity
#         if KNOWN_FACE_MATRIX.shape[0] != len(KNOWN_FACE_IDS):
#             logger.error(f"❌ CACHE CORRUPTION: matrix rows={KNOWN_FACE_MATRIX.shape[0]} but {len(KNOWN_FACE_IDS)} IDs!")
#             return False, None, 0.0
        
#         # Normalize input embedding
#         input_norm = np.linalg.norm(embedding)
#         if input_norm == 0:
#             logger.error("❌ Duplicate check: Input embedding has zero norm!")
#             return False, None, 0.0

#         if input_norm < 0.4:
#             return False, None, 0.0
        
#         embedding = embedding / input_norm
        
#         # Dimension check
#         if KNOWN_FACE_MATRIX.shape[1] != embedding.shape[0]:
#             logger.error(
#                 f"❌ Dimension mismatch: cache expects {KNOWN_FACE_MATRIX.shape[1]} "
#                 f"dimensions but got {embedding.shape[0]}"
#             )
#             return False, None, 0.0
        
#         # Compare against all cached faces
#         scores = np.dot(KNOWN_FACE_MATRIX, embedding)
#         idx = int(np.argmax(scores))
#         best_score = float(scores[idx])
#         best_id = KNOWN_FACE_IDS[idx]


        
#         # OLD:
#         # logger.info(
#         #     f"🔍 DUPLICATE CHECK: "
#         #     f"input_norm={input_norm:.4f}, cache_size={len(KNOWN_FACE_IDS)}, "
#         #     f"best_match={best_id}, similarity={best_score:.4f}, threshold={DUPLICATE_THRESHOLD}"
#         # )


#         logger.info(
#             f"🔍 DUPLICATE CHECK: "
#             f"input_norm={input_norm:.4f}, cache_size={len(KNOWN_FACE_IDS)}, "
#             f"best_match={best_id}, similarity={best_score:.4f}, threshold={effective_threshold:.2f}"
#         )
        
#         # OLD:
#         # if best_score >= DUPLICATE_THRESHOLD:
#         #     logger.info(
#         #         f"✅ DUPLICATE DETECTED: {best_id} "
#         #         f"(similarity={best_score:.3f} >= {DUPLICATE_THRESHOLD})"
#         #     )
#         #     return True, best_id, best_score


#         if best_score >= effective_threshold:
#             # OLD:
#             # logger.info(
#             #     f"DUPLICATE DETECTED: {best_id} "
#             #     f"(similarity={best_score:.3f} >= {effective_threshold:.2f})"
#             # )
#             logger.debug(
#                 f"✅ DUPLICATE DETECTED: {best_id} "
#                 f"(similarity={best_score:.3f} >= {effective_threshold:.2f})"
#             )
#             # OLD:
#             # return True, best_id, best_score
#             #
#             # Canonical duplicate selection:
#             # If an outdoor miss already created a second stored embedding for
#             # the same person, multiple IDs can pass the threshold. Return the
#             # oldest generated face_id so the user consistently gets the
#             # original registration instead of the accidental newer duplicate.
#             matched_idxs = np.where(scores >= effective_threshold)[0]
#             canonical_idx = idx
#             if matched_idxs.size > 1:
#                 canonical_idx = min(
#                     (int(i) for i in matched_idxs),
#                     key=lambda i: str(KNOWN_FACE_IDS[i])
#                 )

#             canonical_id = KNOWN_FACE_IDS[canonical_idx]
#             canonical_score = float(scores[canonical_idx])
#             logger.info(
#                 f"Canonical duplicate selected: {canonical_id} "
#                 f"(canonical_similarity={canonical_score:.3f}, "
#                 f"threshold={effective_threshold:.2f}, "
#                 f"best_match={best_id}, best_similarity={best_score:.3f})"
#             )
#             return True, canonical_id, canonical_score
        
#         if best_score > 0.30:
#             logger.debug(f"ℹ️  Near match: {best_id} (similarity={best_score:.3f})")
        
#         return False, None, best_score


# def get_device_aware_duplicate_threshold(sess: Optional[Dict]) -> float:
#     """
#     Use a stricter duplicate threshold for portable cameras and softer optics.
#     This keeps registration stable across desktop, mobile, and tablet cameras
#     without changing the liveness or spoof engines.
#     """
#     threshold = max(DUPLICATE_THRESHOLD, STRICT_THRESHOLD)

#     if not sess:
#         return threshold

#     device = str(sess.get('portable_client', sess.get('device', 'desktop'))).lower()
#     camera_profile = str(sess.get('camera_profile', 'normal')).lower()
#     face_ratio = float(sess.get('last_face_ratio', 0.0))

#     if device in ('mobile', 'tablet'):
#         threshold = max(threshold, PORTABLE_DUPLICATE_THRESHOLD)

#     if camera_profile in ('low_light', 'low_quality'):
#         threshold += LOW_QUALITY_DUPLICATE_BONUS
#     # OLD:
#     # elif camera_profile == 'over_sharp':
#     #     threshold += 0.02
#     #
#     # Outdoor/high-sharp duplicate rescue:
#     # Sunlight often makes the mobile crop look "over_sharp" and can lower the
#     # same person's similarity just below 0.62. Keep liveness, spoof, and
#     # lighting logic unchanged; only avoid making duplicate matching stricter
#     # for this outdoor profile.
#     elif camera_profile == 'over_sharp':
#         threshold += 0.0

#     if bool(sess.get('far_face')) or face_ratio < 0.10:
#         threshold += FAR_FACE_DUPLICATE_BONUS

#     # OLD:
#     # return min(threshold, 0.68)
#     #
#     # Bright-light duplicate rescue:
#     # Very bright captures can push the ArcFace embedding slightly away from
#     # the user's stored normal-light embedding. Do not change lighting,
#     # liveness, or spoof logic here; only make the final duplicate threshold a
#     # little more tolerant for sessions already classified as bright/overexposed.
#     lighting = (sess.get("lighting_state") or {}).get("condition", "")
#     if lighting in ("very_bright", "overexposed") or camera_profile == "overexposed" or sess.get("bright_mode"):
#         # threshold -= 0.04
#         threshold -= 0.02

#     return min(max(threshold, DUPLICATE_THRESHOLD), 0.68)


# def load_stored_faces(sess: Dict):
#     global CACHE_TIMESTAMP
#     with CACHE_LOCK:
#         sess['stored_faces']  = list(KNOWN_FACE_CACHE)
#         sess['stored_ids']    = list(KNOWN_FACE_IDS)
#         sess['stored_matrix'] = None if KNOWN_FACE_MATRIX is None else KNOWN_FACE_MATRIX.copy()
#         sess['cache_timestamp'] = CACHE_TIMESTAMP
#     logger.info(f"📋 Loaded {len(sess['stored_ids'])} faces into session for duplicate checking")


# def has_registration_spoof_risk(sess: Dict) -> bool:
#     for key in ('photo_streak','screen_streak','replay_streak',
#                 'distance_photo_streak','phone_visible_photo_streak',
#                 'zoom_photo_streak','phone_motion_photo_streak',
#                 'low_light_photo_streak','low_light_rigid_phone_streak',
#                 'low_light_video_streak'):
#         if int(sess.get(key, 0)) >= 2:
#             return True
#     if int(sess.get('raw_photo_streak', 0)) >= 3: return True
#     if int(sess.get('screen_hits', 0))  >= 2:     return True
#     if int(sess.get('replay_hits', 0))  >= 2:     return True
#     return False


# def has_login_spoof_risk(sess: Dict) -> bool:
#     replay_score    = float((sess.get('last_replay_result') or {}).get('score', 0.0))
#     replay_is_true  = bool((sess.get('last_replay_result') or {}).get('is_replay', False))
#     screen_is_true  = bool((sess.get('last_screen_result') or {}).get('is_screen', False))
#     blink_count     = int(sess.get('blink_count', 0))
#     face_ratio      = float(sess.get('last_face_ratio', 0.0))
#     replay_hits     = int(sess.get('replay_hits', 0))
#     replay_streak   = int(sess.get('replay_streak', 0))
#     screen_hits     = int(sess.get('screen_hits', 0))
#     ll_video_streak = int(sess.get('low_light_video_streak', 0))
#     loop_hits       = int(sess.get('loop_hits', 0))

#     repeat_hist = list(sess.get('repeat_hamming_hist', []))
#     repeat_hits = sum(1 for h in repeat_hist if float(h) < 0.020) if repeat_hist else 0

#     if loop_hits >= 2:                                        return True
#     if repeat_hits >= 3 and replay_score >= 45:               return True
#     if (blink_count == 0 and (
#             (replay_is_true and replay_streak >= 1 and replay_score >= 45) or
#             (replay_hits >= 1 and replay_score >= 55) or
#             (ll_video_streak >= 1 and replay_score >= 35) or
#             (screen_is_true and screen_hits >= 1 and replay_score >= 35))):
#         return True
#     if face_ratio >= 0.20:
#         if (replay_score >= 30 and
#                 (replay_is_true or replay_hits>=1 or replay_streak>=1 or loop_hits>=1 or repeat_hits>=2 or screen_is_true)):
#             return True
#         if blink_count == 0 and replay_score >= 25 and (replay_hits >= 1 or screen_hits >= 1):
#             return True
#     return False


# # --------------------------------------------------
# # ROUTES — PAGES
# # --------------------------------------------------

# @app.route("/")
# def home():             return render_template("register.html")

# @app.route("/register")
# def register_page():    return render_template("register.html")

# @app.route("/embed/camera")
# def embed_camera():     return render_template("embed_camera.html")

# @app.route("/login")
# def login_page():       return render_template("login.html")


# # --------------------------------------------------
# # ROUTES — API INIT
# # --------------------------------------------------

# @app.route("/faceapi/api/init_register", methods=["POST"])
# def init_register():
#     try:
#         cid = request.json.get("client_id")
#         if not cid:
#             return jsonify(success=False, error="No client ID"), 400
        
#         logger.info(f"\n{'='*70}")
#         logger.info(f"🔐 REGISTRATION INIT for client {cid}")
#         logger.info(f"{'='*70}")
        
#         with get_session_lock(cid):
#             session_data[cid] = reset_session_data()
#             session_data[cid]['in_progress'] = True
#             session_data[cid]['type']        = 'register'
            
#             # Load stored faces for duplicate checking
#             load_stored_faces(session_data[cid])
            
#             stored_count = len(session_data[cid]['stored_ids'])
        
#         logger.info(
#             f"✅ Registration session initialized:\n"
#             f"   Client: {cid}\n"
#             f"   Cache size: {stored_count} registered users\n"
#             f"   Duplicate detection: {'READY' if stored_count > 0 else 'N/A (empty cache)'}"
#         )
#         logger.info(f"{'='*70}\n")
        
#         return jsonify(success=True)
#     except Exception as e:
#         logger.error(f"❌ Init register error: {e}", exc_info=True)
#         return jsonify(success=False, error=str(e)), 500


# @app.route("/faceapi/api/init_login", methods=["POST"])
# def init_login():
#     try:
#         cid = request.json.get("client_id")
#         if not cid:
#             return jsonify(success=False, error="No client ID"), 400
#         with get_session_lock(cid):
#             session_data[cid] = reset_session_data()
#             session_data[cid]['in_progress'] = True
#             session_data[cid]['type']        = 'login'
#             load_stored_faces(session_data[cid])
#         logger.info(
#             f"🔍 Login initialized for client {cid} "
#             f"({len(session_data[cid]['stored_ids'])} registered users)"
#         )
#         return jsonify(success=True)
#     except Exception as e:
#         logger.error(f"Init login error: {e}", exc_info=True)
#         return jsonify(success=False, error=str(e)), 500




# # def adjust_config_for_device(sess):
# #     if sess.get("device") == "mobile":
# #         Config.MIN_BRIGHTNESS = 5
# #         Config.SIDE_DIFF_THR = 70.0
# #         Config.BACKLIGHT_THR = 35.0
# #         Config.MIN_FACE_SIZE = 60

# #         # Relax spoof detection

# #         Config.PHOTO_SCORE_THR = 65
# #         Config.SCREEN_SCORE_THR = 65

# #         # Motion tolerance
# #         Config.MIN_MOTION_THR = 0.0005
# # --------------------------------------------------
# # ROUTES — MAIN FRAME PROCESSOR
# # --------------------------------------------------





# @app.route("/faceapi/api/process_frame", methods=["POST"])
# def process_frame():
#     cleanup_idle_sessions()

#     cid  = "unknown"
#     lock = None
#     # sess["device"] = data.get("device", "desktop")
#     try:
#         data       = request.get_json(silent=True) or {}
#         cid        = data.get("client_id", "unknown")
#         frame_data = data.get("frame")

#         sess = session_data.get(cid)
#         if not sess or not sess.get('in_progress', False):
#             return jsonify(success=True, stop_sending=True)

#         # OLD:
#         # sess["device"] = data.get("device", "desktop")
#         #
#         # if sess.get("device") == "mobile":
#         #     sess["mode"] = "mobile"
#         #
#         # else:
#         #     sess["mode"] = "desktop"







#         client_device = str(data.get("device", "desktop")).lower()
#         sess["portable_client"] = client_device

#         if client_device in ("mobile", "tablet"):
#             sess["device"] = "mobile"
#             sess["mode"] = "mobile"
#         else:
#             sess["device"] = "desktop"
#             sess["mode"] = "desktop"
            

#         logger.info(f" Device detected: {sess['device']}")

#         sess['last_seen'] = time.time()

#         lock = get_session_lock(cid)
#         if not lock.acquire(blocking=False):
#             return jsonify(success=True, message="Processing...")

#         try:
#             sess = session_data.get(cid)
#             if not sess or not sess['in_progress']:
#                 return jsonify(success=True, stop_sending=True)

#             frame = decode_frame(frame_data)
#             if frame is None:
#                 return jsonify(success=True, message="Invalid frame")

#             if sess['first_frame_time'] is None:
#                 sess['first_frame_time'] = time.time()
#                 logger.info(f"▶️ First frame received for {cid}")

#             face_crop, metadata = detect_face(frame, sess)


#             if metadata is None:
#                 return jsonify({"status": "No "})

#             face_ratio = metadata.get("face_ratio", 0)
            
#             sess["last_face_ratio"] = face_ratio

#             # Distance-based adjust

#             if face_ratio > 0.08:
#                 sess["far_face"] = True
#             else:
#                 sess["far_face"] = False    

#             if face_crop is None or metadata is None:
#                 return jsonify(success=True, message="No face detected")
            
#             from face_embedder import normalize_lighting_advanced
#             face_crop = normalize_lighting_advanced(face_crop)

#             face_crop = cv2.resize(face_crop, (224, 224))

#             from face_auth import analyze_lighting, enhance_for_lighting

#             cond = analyze_lighting(face_crop, sess)
#             face_crop = enhance_for_lighting(face_crop, cond)


#             if "prev_frame" in sess:
#                 prev = sess["prev_frame"]

#                 if prev.shape == face_crop.shape:
#                     face_crop = cv2.resize(face_crop, (prev.shape[1], prev.shape[0]))
                    
#                 diff = np.mean(cv2.absdiff(sess["prev_frame"], face_crop))

#                 if diff < 1.5:
#                     sess["low_motion_frames"] = sess.get("low_motion_frames", 0) + 1

#                 else: 
#                     sess["low_motion_frames"] = 0

            
#             sess["prev_frame"] = face_crop

#             # Reject replay/static frames

#             if sess.get("low_motion_frames", 0) > 10:
#                 sess["in_progress"] = False

#                 return jsonify(
#                     success=True,
#                     message="Possible replay attack detected",
#                     stop_sending=True,
#                     final=True
#                 )
            
#             sess['last_face_ratio'] = float(metadata.get('face_ratio', 0.0))

#             too_close = sess['last_face_ratio'] >= TOO_CLOSE_FACE_RATIO
#             sess['too_close_streak'] = (sess.get('too_close_streak', 0) + 1) if too_close else 0
#             if sess['too_close_streak'] >= TOO_CLOSE_STREAK_LIMIT:
#                 sess['in_progress'] = False
#                 logger.warning(
#                     f"Too-close block for {cid}: "
#                     f"face_ratio={sess['last_face_ratio']:.3f}"
#                 )
#                 return jsonify(
#                     success=True,
#                     message="Too close to camera - move back",
#                     stop_sending=True, final=True
#                 )

#             from face_auth import detect_camera_profile

#             profile = detect_camera_profile(face_crop)
#             sess["camera_profile"] = profile

#             #Adjust behavior

#             if profile == "low_light":
#                 sess["low_light_mode"] = True
            
#             elif profile == "overexposed":
#                 sess["bright_mode"] = True

#             elif profile == "over_sharp":
#                 sess["relax_spoof"] = True


#             # adjust_config_for_device(sess)

#             is_live, status = check_liveness_production(face_crop, metadata, sess, frame)

#             if sess.get('frame_count', 0) % 30 == 0:
#                 try:
#                     ps = get_performance_stats(sess)
#                     if ps:
#                         logger.info(
#                             f"📊 Performance [{cid}]: "
#                             f"FPS={ps.get('fps',0):.1f}, "
#                             f"Processing={ps.get('processing_fps',0):.1f}, "
#                             f"Mode={ps.get('hardware_mode','unknown')}"
#                         )
#                 except Exception as e:
#                     logger.debug(f"Stats error: {e}")

#             terminal_errors = [
#                 "timeout", "screen detected", "photo detected", "photo:",
#                 "fake", "spoof", "video replay", "unable to verify",
#                 "2d image", "very dark", "proper light", "no valid face",
#             ]
#             is_terminal = any(t in status.lower() for t in terminal_errors)
            

#             if is_terminal or sess.get('spoof_detected', False):
#                 sess['in_progress']   = False
#                 sess['spoof_detected'] = True
#                 logger.warning(f"🚫 Spoof/Terminal for {cid}: {status}")
#                 return jsonify(
#                     success=True, message=status, error=status,
#                     stop_sending=True, final=True
#                 )

#             if not is_live:
#                 return jsonify(success=True, message=status)

#             # =================================================================
#             # LIVENESS PASSED
#             # =================================================================

#             if sess.get('liveness_complete_time') is None:
#                 sess['liveness_complete_time'] = time.time()
#                 dur = sess['liveness_complete_time'] - sess['first_frame_time']
#                 logger.info(f"✅ Liveness passed for {cid} in {dur:.2f}s")

#             if not should_recompute_embedding(cid):
#                 return jsonify(success=True, message="Finalizing...")

#             face_for_embedding = face_crop

#             last_physics = sess.get('last_physics')
#             if last_physics and last_physics.get('all_landmarks'):
#                 try:
#                     lm                = last_physics['all_landmarks']
#                     bx, by, bw_, bh_  = metadata['bbox']

#                     left_eye = (
#                         ((lm[33].x  + lm[133].x) / 2.0) * bw_ + bx,
#                         ((lm[33].y  + lm[133].y) / 2.0) * bh_ + by,
#                     )
#                     right_eye = (
#                         ((lm[362].x + lm[263].x) / 2.0) * bw_ + bx,
#                         ((lm[362].y + lm[263].y) / 2.0) * bh_ + by,
#                     )

#                     aligned = align_face_for_arcface(frame, left_eye, right_eye)
                    
#                     if aligned is not None:
#                         face_for_embedding = aligned
#                 except Exception as align_err:
#                     logger.warning(f"Alignment failed for {cid}: {align_err} — using raw crop")

#             embedding, ok = extract_embedding_robust(face_for_embedding, normalize=True)

#             if not ok or embedding is None:
#                 sess['embedding_attempts'] += 1
#                 if sess['embedding_attempts'] > 12:
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="Face unclear - Try again",
#                         stop_sending=True, final=True
#                     )
#                 return jsonify(success=True, message="Processing face...")

#             # Validate embedding quality
#             emb_norm = float(np.linalg.norm(embedding))
#             emb_var  = float(np.var(embedding))
#             logger.debug(f"Embedding quality: norm={emb_norm:.4f}, var={emb_var:.6f}")
            
#             if emb_norm < _EMB_MIN_NORM or emb_var < _EMB_MIN_VAR:
#                 sess['embedding_attempts'] += 1
#                 if sess['embedding_attempts'] > 12:
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="Face unclear - Try again",
#                         stop_sending=True, final=True
#                     )
#                 return jsonify(success=True, message="Processing face...")

#             # ==================================================================
#             # LOGIN
#             # ==================================================================

#             if sess['type'] == 'login':
#                 stored_ids    = sess.get('stored_ids', [])
#                 stored_matrix = sess.get('stored_matrix')
#                 if not stored_ids or stored_matrix is None:
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="No users registered",
#                         stop_sending=True, final=True
#                     )

#                 scores     = np.dot(stored_matrix, embedding)
#                 best_idx   = int(np.argmax(scores))
#                 best_score = float(scores[best_idx])
#                 best_id    = stored_ids[best_idx]

#                 if has_login_spoof_risk(sess) or has_registration_spoof_risk(sess):
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="Spoof suspected - show live face",
#                         stop_sending=True, final=True
#                     )

#                 if sess.get("force_new_id", False):
#                     sess['in_progress'] = False
#                     sess["force_new_id"] = False
#                     logger.warning(f"Login rejected for {cid}: High spoof risk detected")
#                     return jsonify(
#                         success=True, message="Verification failed - show live face",
#                         stop_sending=True, final=True
#                     )

#                 if best_score >= STRICT_THRESHOLD:
#                     sess['in_progress'] = False
#                     total_time = time.time() - sess['start_time']
#                     logger.info(
#                         f"LOGIN SUCCESS: {cid} -> {best_id} "
#                         f"(confidence={best_score:.3f}, time={total_time:.2f}s)"
#                     )
#                     return jsonify(
#                         success=True, message="recognized",
#                         face_id=best_id, confidence=float(best_score),
#                         stop_sending=True, final=True
#                     )

#                 return jsonify(success=True, message=f"Verifying... {int(best_score * 100)}%")

#             # ==================================================================
#             # REGISTER
#             # ==================================================================

#             if has_registration_spoof_risk(sess):
#                 sess['in_progress'] = False
#                 return jsonify(
#                     success=True, message="Photo/Screen suspected - Registration blocked",
#                     stop_sending=True, final=True
#                 )

#             if sess.get("force_new_id", False):
#                 sess['in_progress'] = False
#                 sess["force_new_id"] = False
#                 logger.warning(f"Registration rejected for {cid}: High spoof risk detected")
#                 return jsonify(
#                     success=True, message="Liveness verification failed - try again",
#                     stop_sending=True, final=True
#                 )

#             sess['collected_embeddings'].append(embedding)
#             count = len(sess['collected_embeddings'])
#             logger.debug(f"Registration progress: {count}/{MAX_REGISTRATION_FRAMES}")

#             if count >= MAX_REGISTRATION_FRAMES:
#                 avg    = np.mean(sess['collected_embeddings'], axis=0)
#                 avg   /= np.linalg.norm(avg)
#                 duplicate_threshold = get_device_aware_duplicate_threshold(sess)

#                 # OLD:
#                 # is_dup, dup_id, sim = check_for_duplicate_vectorized(embedding)
#                 #
#                 # if is_dup:
#                 #     sess['in_progress'] = False
#                 #     logger.info(f"✅ DUPLICATE DETECTED: {cid} -> {dup_id} (similarity={sim:.3f})")
#                 #     return jsonify(
#                 #         success=True, message="User already exists",
#                 #         face_id=dup_id, confidence=float(sim),
#                 #         stop_sending=True, final=True
#                 #     )
#                 #
#                 # New flow:
#                 # Confirm duplicate only after averaging the captured registration
#                 # embeddings. Mobile and tablet cameras can produce noisier single
#                 # frames, so delaying this decision avoids false "same person"
#                 # matches for different users.
#                 is_dup, dup_id, sim = check_for_duplicate_vectorized(avg, threshold=duplicate_threshold)

#                 if is_dup:
#                     sess['in_progress'] = False
#                     logger.info(
#                         f"✅ DUPLICATE DETECTED: {cid} -> {dup_id} "
#                         f"(similarity={sim:.3f}, threshold={duplicate_threshold:.2f}, "
#                         f"device={sess.get('portable_client', sess.get('device'))}, "
#                         f"profile={sess.get('camera_profile', 'normal')})"
#                     )
#                     return jsonify(
#                         success=True, message="User already exists",
#                         face_id=dup_id, confidence=float(sim),
#                         stop_sending=True, final=True
#                     )

#                 new_id = generate_simple_face_id()
                
#                 # Save to database
#                 logger.info(f"💾 Saving to database: face_id={new_id}")
#                 insert_users(new_id, avg.astype(np.float32).tobytes())
                
#                 # Add to cache
#                 logger.info(f"📦 Adding to cache: face_id={new_id}")
#                 add_to_face_cache(new_id, avg)
                
#                 sess['in_progress'] = False
#                 total_time = time.time() - sess['start_time']
#                 logger.info(
#                     f"✅ REGISTRATION SUCCESS: {cid} -> {new_id} "
#                     f"(time={total_time:.2f}s, embeddings={count})"
#                 )
#                 return jsonify(
#                     success=True, message="registered",
#                     face_id=new_id, stop_sending=True, final=True
#                 )

#             return jsonify(success=True, message=f"Capturing... {count}/{MAX_REGISTRATION_FRAMES}")

#         finally:
#             if lock and lock.locked():
#                 lock.release()

#     except Exception as e:
#         logger.error(f"❌ Frame processing error for {cid}: {e}", exc_info=True)
#         if lock:
#             try:
#                 lock.release()
#             except Exception:
#                 pass
#         return jsonify(success=False, message=f"Error: {str(e)}")


# # --------------------------------------------------
# # ROUTES — UTILITIES
# # --------------------------------------------------

# @app.route("/api/stats", methods=["GET"])
# def get_stats():
#     try:
#         with CACHE_LOCK:
#             total_users = len(KNOWN_FACE_CACHE)
#         active_sessions = sum(1 for s in session_data.values() if s.get('in_progress', False))
#         return jsonify({
#             "success": True,
#             "total_users": total_users,
#             "active_sessions": active_sessions,
#             "session_count": len(session_data),
#             "thresholds": {"strict": STRICT_THRESHOLD, "duplicate": DUPLICATE_THRESHOLD},
#         })
#     except Exception as e:
#         logger.error(f"Stats error: {e}")
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/debug/cache-info", methods=["GET"])
# def debug_cache_info():
#     """
#     Debug endpoint to check cache status.
#     """
#     try:
#         with CACHE_LOCK:
#             cache_info = {
#                 "cache_exists": KNOWN_FACE_MATRIX is not None,
#                 "total_faces": len(KNOWN_FACE_CACHE),
#                 "face_ids": list(KNOWN_FACE_IDS),
#                 "matrix_shape": KNOWN_FACE_MATRIX.shape if KNOWN_FACE_MATRIX is not None else None,
#                 "cache_timestamp": CACHE_TIMESTAMP,
#                 "cache_age_seconds": round(time.time() - CACHE_TIMESTAMP, 2) if CACHE_TIMESTAMP > 0 else 0,
#             }
        
#         logger.info(f"Cache info requested: {cache_info}")
        
#         return jsonify({
#             "success": True,
#             "cache": cache_info
#         })
#     except Exception as e:
#         logger.error(f"Debug cache info error: {e}")
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/debug/test-duplicate/<face_id>", methods=["GET"])
# def debug_test_duplicate(face_id):
#     """
#     Debug endpoint to test duplicate detection.
#     """
#     try:
#         with CACHE_LOCK:
#             if face_id not in KNOWN_FACE_IDS:
#                 return jsonify({
#                     "success": False,
#                     "error": f"Face ID '{face_id}' not found",
#                     "available_ids": list(KNOWN_FACE_IDS)
#                 }), 404
            
#             idx = KNOWN_FACE_IDS.index(face_id)
#             target_embedding = KNOWN_FACE_CACHE[idx][1]
            
#             # Test duplicate detection
#             is_dup, dup_id, sim = check_for_duplicate_vectorized(target_embedding)
            
#             # Get all scores
#             scores = np.dot(KNOWN_FACE_MATRIX, target_embedding)
#             all_scores = [
#                 {
#                     "face_id": fid,
#                     "similarity": float(scores[i]),
#                     "is_duplicate": float(scores[i]) >= DUPLICATE_THRESHOLD
#                 }
#                 for i, fid in enumerate(KNOWN_FACE_IDS)
#             ]
#             all_scores = sorted(all_scores, key=lambda x: x['similarity'], reverse=True)
        
#         return jsonify({
#             "success": True,
#             "face_id": face_id,
#             "duplicate_detected": is_dup,
#             "duplicate_match": dup_id,
#             "best_similarity": float(sim),
#             "threshold": DUPLICATE_THRESHOLD,
#             "all_matches": all_scores
#         })
#     except Exception as e:
#         logger.error(f"Debug duplicate test error: {e}")
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/api/cache-refresh", methods=["POST"])
# def cache_refresh():
#     """
#     Manually refresh the cache from database.
#     """
#     try:
#         logger.info("📦 Manual cache refresh requested...")
#         initialize_face_cache()
        
#         with CACHE_LOCK:
#             total = len(KNOWN_FACE_CACHE)
        
#         return jsonify({
#             "success": True,
#             "message": f"Cache refreshed with {total} faces",
#             "total_faces": total
#         })
#     except Exception as e:
#         logger.error(f"Cache refresh error: {e}", exc_info=True)
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/faceapi/api/cleanup", methods=["POST"])
# def cleanup_idle_sessions():
#     """Remove sessions that have stopped sending frames (idle > 60 s)."""
#     now       = time.time()
#     to_delete = [
#         cid for cid, sess in session_data.items()
#         if now - sess.get('last_seen', now) > 60
#     ]
#     for cid in to_delete:
#         session_data.pop(cid, None)
#         session_locks.pop(cid, None)
#     if to_delete:
#         logger.info(f"🧹 Removed {len(to_delete)} idle session(s)")
#     return jsonify({"success": True, "removed": len(to_delete)})


# # --------------------------------------------------
# # ENTRY POINT
# # --------------------------------------------------

# if __name__ == "__main__":
#     logger.info("=" * 70)
#     logger.info("🚀 STARTING FLASK FACE AUTH SYSTEM")
#     logger.info("=" * 70)
    
#     logger.info("\n📦 INITIALIZING FACE CACHE FROM DATABASE...")
#     initialize_face_cache()
    
#     # Verify cache
#     with CACHE_LOCK:
#         loaded_count = len(KNOWN_FACE_CACHE)
#         has_matrix = KNOWN_FACE_MATRIX is not None
    
#     logger.info("\n" + "=" * 70)
#     logger.info("✅ STARTUP VERIFICATION")
#     logger.info("=" * 70)
    
#     if loaded_count > 0:
#         logger.info(f"✅ Cache loaded: {loaded_count} faces")
#         logger.info(f"✅ Duplicate detection: READY")
#         logger.info(f"✅ Matrix shape: {KNOWN_FACE_MATRIX.shape}")
#     else:
#         logger.warning(f"⚠️  Cache is EMPTY - first registration will create new ID")
#         logger.warning(f"⚠️  Duplicate detection: Will be available after first registration")
    
#     logger.info(f"\n✅ Configuration:")
#     logger.info(f"   Duplicate threshold: {DUPLICATE_THRESHOLD}")
#     logger.info(f"   Strict threshold: {STRICT_THRESHOLD}")
#     logger.info(f"   Max registration frames: {MAX_REGISTRATION_FRAMES}")
    
#     logger.info(f"\n🔗 DEBUG ENDPOINTS:")
#     logger.info(f"   GET  /debug/cache-info           → Check cache contents")
#     logger.info(f"   GET  /debug/test-duplicate/<id>  → Test duplicate detection")
#     logger.info(f"   POST /api/cache-refresh          → Refresh cache from DB")
#     logger.info(f"   GET  /api/stats                  → System statistics")
    
#     logger.info("\n" + "=" * 70)
#     logger.info("✅ SYSTEM READY - Listening on 0.0.0.0:5000")
#     logger.info("=" * 70 + "\n")
    
#     app.run(host="0.0.0.0", port=5000, threaded=True, debug=False)











## This is the testing the version of 2.24 becuase we have two solution and want to finalized which souldtion that we should be make the final one 


# from flask import Flask, render_template, jsonify, request
# from flask_cors import CORS
# from db import insert_users, get_all_face_embeddings, create_tables
# from face_embedder import extract_embedding_robust
# from face_auth import (
#     Config,
#     detect_face,
#     check_liveness_production,
#     get_performance_stats,
#     align_face_for_arcface,
# )
# import base64
# import numpy as np
# import cv2
# import time
# import logging
# import threading
# from typing import Dict, Optional
# from collections import deque

# # --------------------------------------------------
# # LOGGING SETUP
# # --------------------------------------------------
# logging.basicConfig(
#     level=logging.DEBUG,  # Set to DEBUG for comprehensive logging
#     format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
# )
# logger = logging.getLogger(__name__)

# # --------------------------------------------------
# # FLASK APP SETUP
# # --------------------------------------------------
# app = Flask(__name__)
# app.secret_key = "system_secure_key_x"
# CORS(app)

# create_tables()



# # --------------------------------------------------
# # CONFIGURATION
# # --------------------------------------------------
# LAST_EMBEDDING    = {}
# EMBEDDING_COOLDOWN = 0.25
# STRICT_THRESHOLD  = 0.52
# DUPLICATE_THRESHOLD = 0.40
# PORTABLE_DUPLICATE_THRESHOLD = 0.58
# LOW_QUALITY_DUPLICATE_BONUS = 0.03
# FAR_FACE_DUPLICATE_BONUS = 0.02
# # OLD:
# # Duplicate registration used device/profile bonuses up to 0.60+.
# # That allowed the same live user to pass login-level similarity but still
# # create a new ID during registration in outdoor/bright/back-lit tests.
# REGISTRATION_UNCERTAIN_THRESHOLD = 0.48
# # MAX_REGISTRATION_FRAMES = 2
# # MAX_REGISTRATION_FRAMES = 4
# MAX_REGISTRATION_FRAMES = 3
# TOO_CLOSE_FACE_RATIO  = 0.26
# TOO_CLOSE_STREAK_LIMIT = 2

# KNOWN_FACE_CACHE  = []
# KNOWN_FACE_IDS    = []
# KNOWN_FACE_MATRIX = None
# CACHE_LOCK        = threading.Lock()
# CACHE_TIMESTAMP   = 0.0
# session_data: Dict[str, Dict] = {}
# session_locks: Dict[str, threading.Lock] = {}
# _session_locks_guard = threading.Lock()
# _id_counter = 0
# _id_lock    = threading.Lock()

# SESSION_TIMEOUT       = 45
# QUALITY_FAIL_THRESHOLD = 25

# _EMB_MIN_NORM = 0.50   
# _EMB_MIN_VAR  = 2e-4


# # --------------------------------------------------
# # HELPER FUNCTIONS
# # --------------------------------------------------

# def generate_simple_face_id() -> str:
#     global _id_counter
#     with _id_lock:
#         _id_counter += 1
#         return f"{int(time.time()*1000)}{_id_counter:04d}"


# def get_session_lock(client_id: str) -> threading.Lock:
#     with _session_locks_guard:
#         if client_id not in session_locks:
#             session_locks[client_id] = threading.Lock()
#         return session_locks[client_id]


# def reset_session_data() -> Dict:
#     from face_auth import Config
    
#     return {
#         'in_progress':          False,
#         'type':                 None,
#         'final_response_sent':  False,
#         'collected_embeddings': [],
#         'stored_faces':         [],
#         'stored_ids':           [],
#         'stored_matrix':        None,
#         'liveness_passed':      False,
#         'liveness_start':       None,
#         'frame_count':          0,
#         'processed_frame_count': 0,
#         'embedding_attempts':   0,
#         'start_time':           time.time(),
#         'spoof_detected':       False,
#         'first_frame_time':     None,
#         'liveness_complete_time': None,
#         'bad_quality_count':    0,
#         'last_success_time':    None,
#         'last_seen':            time.time(),
#         'blink_state':          'open',
#         'blink_cnt':            0,
#         'blink_frm':            0,
#         'ai_h':                 deque(maxlen=Config.AI_HIST_LEN),
#         'last_physics':         None,
#         'too_close_streak':     0,
#         'spoof_risk_level':     0,
#         'force_new_id':         False,
#     }


# def decode_frame(frame_data: str) -> Optional[np.ndarray]:
#     try:
#         if not frame_data:
#             return None
#         if ',' in frame_data:
#             frame_data = frame_data.split(',')[1]
#         nparr = np.frombuffer(base64.b64decode(frame_data), np.uint8)
#         frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
#         if frame is None:
#             return None
        
        
#         # if max(frame.shape[:2]) > 800:
#         #     scale = 640 / max(frame.shape[:2])
#         #     frame = cv2.resize(frame, None, fx=scale, fy=scale)

#         h, w = frame.shape[:2]

#         if w > 800:
#             scale = 800 / w
#             frame = cv2.resize(frame, (int(w * scale), int(h * scale  )))
#         return frame
#     except Exception as e:
#         logger.error(f"Frame decode error: {e}")
#         return None


# def should_recompute_embedding(client_id: str) -> bool:
#     now  = time.time()
#     last = LAST_EMBEDDING.get(client_id, 0)
#     if now - last >= EMBEDDING_COOLDOWN:
#         LAST_EMBEDDING[client_id] = now
#         return True
#     return False


# # --------------------------------------------------
# # CACHE MANAGEMENT
# # --------------------------------------------------

# def initialize_face_cache():
#     """
#     Initialize face cache from database with comprehensive logging and validation.
#     """
#     global KNOWN_FACE_CACHE, KNOWN_FACE_IDS, KNOWN_FACE_MATRIX, CACHE_TIMESTAMP
#     with CACHE_LOCK:
#         logger.info("=" * 70)
#         logger.info("🔄 CACHE INITIALIZATION STARTED")
#         logger.info("=" * 70)
        
#         KNOWN_FACE_CACHE  = []
#         KNOWN_FACE_IDS    = []
#         KNOWN_FACE_MATRIX = None
#         CACHE_TIMESTAMP   = time.time()

#         try:
#             users = get_all_face_embeddings()
#             logger.info(f"📊 Database query returned {len(users) if users else 0} faces")
            
#             if not users or len(users) == 0:
#                 logger.warning("⚠️  No faces found in database - empty cache initialized")
#             else:
#                 for idx, (fid, emb_bytes) in enumerate(users):
#                     try:
#                         # Validate embedding bytes
#                         if not emb_bytes or len(emb_bytes) == 0:
#                             logger.error(f"❌ Face {fid}: Empty embedding bytes - skipped!")
#                             continue
                        
#                         # Reconstruct embedding from bytes
#                         emb = np.frombuffer(emb_bytes, dtype=np.float32)
#                         original_norm = float(np.linalg.norm(emb))
                        
#                         if original_norm == 0:
#                             logger.error(f"❌ Face {fid}: Zero-norm embedding - skipped!")
#                             continue
                        
#                         # Normalize
#                         emb = emb / original_norm
                        
#                         KNOWN_FACE_CACHE.append((fid, emb))
#                         KNOWN_FACE_IDS.append(fid)
                        
#                         logger.info(
#                             f"✅ Loaded: face_id={fid}, "
#                             f"embedding_shape={emb.shape}, original_norm={original_norm:.4f}"
#                         )
#                     except Exception as e:
#                         logger.error(f"❌ Error loading face {fid}: {e}")
#                         continue

#                 if KNOWN_FACE_CACHE:
#                     KNOWN_FACE_MATRIX = np.stack([e for _, e in KNOWN_FACE_CACHE]).astype(np.float32)
#                     logger.info(
#                         f"✅ Cache matrix built: "
#                         f"shape={KNOWN_FACE_MATRIX.shape}, faces={len(KNOWN_FACE_CACHE)}"
#                     )
            
#             logger.info("=" * 70)
#             logger.info(f"✅ CACHE INITIALIZATION COMPLETE - {len(KNOWN_FACE_CACHE)} faces ready")
#             logger.info("=" * 70)
            
#         except Exception as e:
#             logger.error(f"❌ CRITICAL: Cache initialization failed: {e}", exc_info=True)
#             raise


# def add_to_face_cache(face_id: str, embedding: np.ndarray):
#     global KNOWN_FACE_MATRIX, CACHE_TIMESTAMP
#     with CACHE_LOCK:
#         n = np.linalg.norm(embedding)
#         if n > 0:
#             embedding = embedding / n
#         KNOWN_FACE_CACHE.append((face_id, embedding))
#         KNOWN_FACE_IDS.append(face_id)
#         row = embedding.astype(np.float32)
#         KNOWN_FACE_MATRIX = (
#             np.expand_dims(row, axis=0)
#             if KNOWN_FACE_MATRIX is None
#             else np.vstack((KNOWN_FACE_MATRIX, row))
#         )
#         CACHE_TIMESTAMP = time.time()
#         logger.info(
#             f"✅ Added to cache: face_id={face_id}, "
#             f"total_faces={len(KNOWN_FACE_CACHE)}, matrix_shape={KNOWN_FACE_MATRIX.shape}"
#         )


# def check_for_duplicate_vectorized(embedding: np.ndarray, threshold: Optional[float] = None):
#     """
#     Check for duplicate with validation and logging.
#     """
#     effective_threshold = float(DUPLICATE_THRESHOLD if threshold is None else threshold)

#     with CACHE_LOCK:
#         # Validate input
#         if embedding is None or embedding.size == 0:
#             logger.warning("⚠️  Duplicate check: Empty input embedding")
#             return False, None, 0.0
        
#         if KNOWN_FACE_MATRIX is None or not KNOWN_FACE_IDS:
#             logger.warning(f"⚠️  Duplicate check: Cache empty (matrix={KNOWN_FACE_MATRIX is None}, ids={len(KNOWN_FACE_IDS)})")
#             return False, None, 0.0
        
#         # Validate cache integrity
#         if KNOWN_FACE_MATRIX.shape[0] != len(KNOWN_FACE_IDS):
#             logger.error(f"❌ CACHE CORRUPTION: matrix rows={KNOWN_FACE_MATRIX.shape[0]} but {len(KNOWN_FACE_IDS)} IDs!")
#             return False, None, 0.0
        
#         # Normalize input embedding
#         input_norm = np.linalg.norm(embedding)
#         if input_norm == 0:
#             logger.error("❌ Duplicate check: Input embedding has zero norm!")
#             return False, None, 0.0
        
#         embedding = embedding / input_norm
        
#         # Dimension check
#         if KNOWN_FACE_MATRIX.shape[1] != embedding.shape[0]:
#             logger.error(
#                 f"❌ Dimension mismatch: cache expects {KNOWN_FACE_MATRIX.shape[1]} "
#                 f"dimensions but got {embedding.shape[0]}"
#             )
#             return False, None, 0.0
        
#         # Compare against all cached faces
#         scores = np.dot(KNOWN_FACE_MATRIX, embedding)
#         idx = int(np.argmax(scores))
#         best_score = float(scores[idx])
#         best_id = KNOWN_FACE_IDS[idx]


        
#         # OLD:
#         # logger.info(
#         #     f"🔍 DUPLICATE CHECK: "
#         #     f"input_norm={input_norm:.4f}, cache_size={len(KNOWN_FACE_IDS)}, "
#         #     f"best_match={best_id}, similarity={best_score:.4f}, threshold={DUPLICATE_THRESHOLD}"
#         # )


#         logger.info(
#             f"🔍 DUPLICATE CHECK: "
#             f"input_norm={input_norm:.4f}, cache_size={len(KNOWN_FACE_IDS)}, "
#             f"best_match={best_id}, similarity={best_score:.4f}, threshold={effective_threshold:.2f}"
#         )
        
#         # OLD:
#         # if best_score >= DUPLICATE_THRESHOLD:
#         #     logger.info(
#         #         f"✅ DUPLICATE DETECTED: {best_id} "
#         #         f"(similarity={best_score:.3f} >= {DUPLICATE_THRESHOLD})"
#         #     )
#         #     return True, best_id, best_score


#         if best_score >= effective_threshold:
#             logger.info(
#                 f"✅ DUPLICATE DETECTED: {best_id} "
#                 f"(similarity={best_score:.3f} >= {effective_threshold:.2f})"
#             )
#             return True, best_id, best_score
        
#         if best_score > 0.30:
#             logger.debug(f"ℹ️  Near match: {best_id} (similarity={best_score:.3f})")
        
#         return False, None, best_score


# def get_device_aware_duplicate_threshold(sess: Optional[Dict]) -> float:
#     """
#     Use a stricter duplicate threshold for portable cameras and softer optics.
#     This keeps registration stable across desktop, mobile, and tablet cameras
#     without changing the liveness or spoof engines.
#     """
#     # OLD:
#     # threshold = max(DUPLICATE_THRESHOLD, STRICT_THRESHOLD)
#     #
#     # if not sess:
#     #     return threshold
#     #
#     # device = str(sess.get('portable_client', sess.get('device', 'desktop'))).lower()
#     # camera_profile = str(sess.get('camera_profile', 'normal')).lower()
#     # face_ratio = float(sess.get('last_face_ratio', 0.0))
#     #
#     # if device in ('mobile', 'tablet'):
#     #     threshold = max(threshold, PORTABLE_DUPLICATE_THRESHOLD)
#     #
#     #     # Lighting fixes for mobile/tablet cameras can cause more false duplicates, so we add a bonus
#     #     lighting = str(sess.get("lighting_state", {}).get("condition", "")).lower()
#     #     if lighting in ("overexposed", "very_bright"):
#     #         threshold += 0.04
#     #
#     # if camera_profile in ('low_light', 'low_quality'):
#     #     threshold += LOW_QUALITY_DUPLICATE_BONUS
#     # elif camera_profile == 'over_sharp':
#     #     threshold += 0.02
#     #
#     # if bool(sess.get('far_face')) or face_ratio < 0.10:
#     #     threshold += FAR_FACE_DUPLICATE_BONUS
#     #
#     # return min(threshold, 0.68)
#     return max(DUPLICATE_THRESHOLD, STRICT_THRESHOLD)


# def load_stored_faces(sess: Dict):
#     global CACHE_TIMESTAMP
#     with CACHE_LOCK:
#         sess['stored_faces']  = list(KNOWN_FACE_CACHE)
#         sess['stored_ids']    = list(KNOWN_FACE_IDS)
#         sess['stored_matrix'] = None if KNOWN_FACE_MATRIX is None else KNOWN_FACE_MATRIX.copy()
#         sess['cache_timestamp'] = CACHE_TIMESTAMP
#     logger.info(f"📋 Loaded {len(sess['stored_ids'])} faces into session for duplicate checking")


# def has_registration_spoof_risk(sess: Dict) -> bool:
#     for key in ('photo_streak','screen_streak','replay_streak',
#                 'distance_photo_streak','phone_visible_photo_streak',
#                 'zoom_photo_streak','phone_motion_photo_streak',
#                 'low_light_photo_streak','low_light_rigid_phone_streak',
#                 'low_light_video_streak'):
#         if int(sess.get(key, 0)) >= 2:
#             return True
#     if int(sess.get('raw_photo_streak', 0)) >= 3: return True
#     if int(sess.get('screen_hits', 0))  >= 2:     return True
#     if int(sess.get('replay_hits', 0))  >= 2:     return True
#     return False


# def has_login_spoof_risk(sess: Dict) -> bool:
#     replay_score    = float((sess.get('last_replay_result') or {}).get('score', 0.0))
#     replay_is_true  = bool((sess.get('last_replay_result') or {}).get('is_replay', False))
#     screen_is_true  = bool((sess.get('last_screen_result') or {}).get('is_screen', False))
#     blink_count     = int(sess.get('blink_count', 0))
#     face_ratio      = float(sess.get('last_face_ratio', 0.0))
#     replay_hits     = int(sess.get('replay_hits', 0))
#     replay_streak   = int(sess.get('replay_streak', 0))
#     screen_hits     = int(sess.get('screen_hits', 0))
#     ll_video_streak = int(sess.get('low_light_video_streak', 0))
#     loop_hits       = int(sess.get('loop_hits', 0))

#     repeat_hist = list(sess.get('repeat_hamming_hist', []))
#     repeat_hits = sum(1 for h in repeat_hist if float(h) < 0.020) if repeat_hist else 0

#     if loop_hits >= 2:                                        return True
#     if repeat_hits >= 3 and replay_score >= 45:               return True
#     if (blink_count == 0 and (
#             (replay_is_true and replay_streak >= 1 and replay_score >= 45) or
#             (replay_hits >= 1 and replay_score >= 55) or
#             (ll_video_streak >= 1 and replay_score >= 35) or
#             (screen_is_true and screen_hits >= 1 and replay_score >= 35))):
#         return True
#     if face_ratio >= 0.20:
#         if (replay_score >= 30 and
#                 (replay_is_true or replay_hits>=1 or replay_streak>=1 or loop_hits>=1 or repeat_hits>=2 or screen_is_true)):
#             return True
#         if blink_count == 0 and replay_score >= 25 and (replay_hits >= 1 or screen_hits >= 1):
#             return True
#     return False


# # --------------------------------------------------
# # ROUTES — PAGES
# # --------------------------------------------------

# @app.route("/")
# def home():             return render_template("register.html")

# @app.route("/register")
# def register_page():    return render_template("register.html")

# @app.route("/embed/camera")
# def embed_camera():     return render_template("embed_camera.html")

# @app.route("/login")
# def login_page():       return render_template("login.html")


# # --------------------------------------------------
# # ROUTES — API INIT
# # --------------------------------------------------

# @app.route("/faceapi/api/init_register", methods=["POST"])
# def init_register():
#     try:
#         cid = request.json.get("client_id")
#         if not cid:
#             return jsonify(success=False, error="No client ID"), 400
        
#         logger.info(f"\n{'='*70}")
#         logger.info(f"🔐 REGISTRATION INIT for client {cid}")
#         logger.info(f"{'='*70}")
        
#         with get_session_lock(cid):
#             session_data[cid] = reset_session_data()
#             session_data[cid]['in_progress'] = True
#             session_data[cid]['type']        = 'register'
            
#             # Load stored faces for duplicate checking
#             load_stored_faces(session_data[cid])
            
#             stored_count = len(session_data[cid]['stored_ids'])
        
#         logger.info(
#             f"✅ Registration session initialized:\n"
#             f"   Client: {cid}\n"
#             f"   Cache size: {stored_count} registered users\n"
#             f"   Duplicate detection: {'READY' if stored_count > 0 else 'N/A (empty cache)'}"
#         )
#         logger.info(f"{'='*70}\n")
        
#         return jsonify(success=True)
#     except Exception as e:
#         logger.error(f"❌ Init register error: {e}", exc_info=True)
#         return jsonify(success=False, error=str(e)), 500


# @app.route("/faceapi/api/init_login", methods=["POST"])
# def init_login():
#     try:
#         cid = request.json.get("client_id")
#         if not cid:
#             return jsonify(success=False, error="No client ID"), 400
#         with get_session_lock(cid):
#             session_data[cid] = reset_session_data()
#             session_data[cid]['in_progress'] = True
#             session_data[cid]['type']        = 'login'
#             load_stored_faces(session_data[cid])
#         logger.info(
#             f"🔍 Login initialized for client {cid} "
#             f"({len(session_data[cid]['stored_ids'])} registered users)"
#         )
#         return jsonify(success=True)
#     except Exception as e:
#         logger.error(f"Init login error: {e}", exc_info=True)
#         return jsonify(success=False, error=str(e)), 500




# # def adjust_config_for_device(sess):
# #     if sess.get("device") == "mobile":
# #         Config.MIN_BRIGHTNESS = 5
# #         Config.SIDE_DIFF_THR = 70.0
# #         Config.BACKLIGHT_THR = 35.0
# #         Config.MIN_FACE_SIZE = 60

# #         # Relax spoof detection

# #         Config.PHOTO_SCORE_THR = 65
# #         Config.SCREEN_SCORE_THR = 65

# #         # Motion tolerance
# #         Config.MIN_MOTION_THR = 0.0005
# # --------------------------------------------------
# # ROUTES — MAIN FRAME PROCESSOR
# # --------------------------------------------------





# @app.route("/faceapi/api/process_frame", methods=["POST"])
# def process_frame():
#     cleanup_idle_sessions()

#     cid  = "unknown"
#     lock = None
#     # sess["device"] = data.get("device", "desktop")
#     try:
#         data       = request.get_json(silent=True) or {}
#         cid        = data.get("client_id", "unknown")
#         frame_data = data.get("frame")

#         sess = session_data.get(cid)
#         if not sess or not sess.get('in_progress', False):
#             return jsonify(success=True, stop_sending=True)

#         # OLD:
#         # sess["device"] = data.get("device", "desktop")
#         #
#         # if sess.get("device") == "mobile":
#         #     sess["mode"] = "mobile"
#         #
#         # else:
#         #     sess["mode"] = "desktop"







#         client_device = str(data.get("device", "desktop")).lower()
#         sess["portable_client"] = client_device

#         if client_device in ("mobile", "tablet"):
#             sess["device"] = "mobile"
#             sess["mode"] = "mobile"
#         else:
#             sess["device"] = "desktop"
#             sess["mode"] = "desktop"
            

#         logger.info(f" Device detected: {sess['device']}")

#         sess['last_seen'] = time.time()

#         lock = get_session_lock(cid)
#         if not lock.acquire(blocking=False):
#             return jsonify(success=True, message="Processing...")

#         try:
#             sess = session_data.get(cid)
#             if not sess or not sess['in_progress']:
#                 return jsonify(success=True, stop_sending=True)

#             frame = decode_frame(frame_data)
#             if frame is None:
#                 return jsonify(success=True, message="Invalid frame")

#             if sess['first_frame_time'] is None:
#                 sess['first_frame_time'] = time.time()
#                 logger.info(f"▶️ First frame received for {cid}")

#             face_crop, metadata = detect_face(frame, sess)


#             if metadata is None:
#                 return jsonify({"status": "No "})

#             face_ratio = metadata.get("face_ratio", 0)
            
#             sess["last_face_ratio"] = face_ratio

#             # Distance-based adjust

#             # OLD:
#             # if face_ratio > 0.08:
#             #     sess["far_face"] = True
#             # else:
#             #     sess["far_face"] = False
#             if face_ratio < 0.08:
#                 sess["far_face"] = True
#             else:
#                 sess["far_face"] = False    

#             if face_crop is None or metadata is None:
#                 return jsonify(success=True, message="No face detected")
            
#             from face_embedder import normalize_lighting_advanced
#             face_crop = normalize_lighting_advanced(face_crop)

#             face_crop = cv2.resize(face_crop, (224, 224))
#             face_crop = cv2.normalize(face_crop, None, 0, 255, cv2.NORM_MINMAX)

#             from face_auth import analyze_lighting, enhance_for_lighting

#             cond = analyze_lighting(face_crop, sess)
#             # OLD:
#             # face_crop = enhance_for_lighting(face_crop, cond)
#             face_before_enhance = face_crop
#             enhanced_face = enhance_for_lighting(face_crop, cond)
#             if enhanced_face is None or not isinstance(enhanced_face, np.ndarray) or enhanced_face.size == 0:
#                 logger.debug(f"Lighting enhancement returned empty frame for {cid}; using detected crop")
#                 face_crop = face_before_enhance
#             else:
#                 face_crop = enhanced_face


#             if "prev_frame" in sess:
#                 prev = sess["prev_frame"]

#                 # if prev.shape == face_crop.shape:
#                 #     face_crop = cv2.resize(face_crop, (prev.shape[1], prev.shape[0]))

#                 # prev = sess.get("prev_frame")

#                 # if isinstance(prev, np.ndarray) and isinstance(face_crop, np.ndarray):
#                 #     face_crop = cv2.resize(face_crop, (prev.shape[1], prev.shape[0]))
#                 #     pass
                    
#                 # diff = np.mean(cv2.absdiff(sess["prev_frame"], face_crop))

#                 # if diff < 1.5:
#                 #     sess["low_motion_frames"] = sess.get("low_motion_frames", 0) + 1

#                 # else: 
#                 #     sess["low_motion_frames"] = 0


#                 prev = sess.get("prev_frame")

#                 if isinstance(prev, np.ndarray) and isinstance(face_crop, np.ndarray):
#                     if prev.shape != face_crop.shape:
#                         face_crop = cv2.resize(face_crop, (prev.shape[1], prev.shape[0]))

#                     diff = np.mean(cv2.absdiff(prev, face_crop))

#                 else:
#                     diff = 0

            
#             # sess["prev_frame"] = face_crop

#             if isinstance(face_crop, np.ndarray):
#                 sess["prev_frame"] = face_crop.copy()

#             # Reject replay/static frames

#             if sess.get("low_motion_frames", 0) > 10:
#                 sess["in_progress"] = False

#                 return jsonify(
#                     success=True,
#                     message="Possible replay attack detected",
#                     stop_sending=True,
#                     final=True
#                 )
            
#             sess['last_face_ratio'] = float(metadata.get('face_ratio', 0.0))

#             too_close = sess['last_face_ratio'] >= TOO_CLOSE_FACE_RATIO
#             sess['too_close_streak'] = (sess.get('too_close_streak', 0) + 1) if too_close else 0
#             if sess['too_close_streak'] >= TOO_CLOSE_STREAK_LIMIT:
#                 sess['in_progress'] = False
#                 logger.warning(
#                     f"Too-close block for {cid}: "
#                     f"face_ratio={sess['last_face_ratio']:.3f}"
#                 )
#                 return jsonify(
#                     success=True,
#                     message="Too close to camera - move back",
#                     stop_sending=True, final=True
#                 )

#             from face_auth import detect_camera_profile

#             profile = detect_camera_profile(face_crop)
#             sess["camera_profile"] = profile

#             #Adjust behavior

#             if profile == "low_light":
#                 sess["low_light_mode"] = True
            
#             elif profile == "overexposed":
#                 sess["bright_mode"] = True

#             elif profile == "over_sharp":
#                 sess["relax_spoof"] = True


#             # adjust_config_for_device(sess)

#             if face_crop is None or not isinstance(face_crop, np.ndarray) or face_crop.size == 0:
#                 return jsonify(success=True, message="Hold steady...")
            
#             h, w = face_crop.shape[:2]
#             if h < 30 or w < 30:
#                 return jsonify(success=True, message="Move closer")

#             is_live, status = check_liveness_production(face_crop, metadata, sess, frame)

#             if sess.get('frame_count', 0) % 30 == 0:
#                 try:
#                     ps = get_performance_stats(sess)
#                     if ps:
#                         logger.info(
#                             f"📊 Performance [{cid}]: "
#                             f"FPS={ps.get('fps',0):.1f}, "
#                             f"Processing={ps.get('processing_fps',0):.1f}, "
#                             f"Mode={ps.get('hardware_mode','unknown')}"
#                         )
#                 except Exception as e:
#                     logger.debug(f"Stats error: {e}")

#             terminal_errors = [
#                 "timeout", "screen detected", "photo detected", "photo:",
#                 "fake", "spoof", "video replay", "unable to verify",
#                 "2d image", "very dark", "proper light", "no valid face",
#             ]
#             is_terminal = any(t in status.lower() for t in terminal_errors)
            

#             if is_terminal or sess.get('spoof_detected', False):
#                 sess['in_progress']   = False
#                 sess['spoof_detected'] = True
#                 logger.warning(f"🚫 Spoof/Terminal for {cid}: {status}")
#                 return jsonify(
#                     success=True, message=status, error=status,
#                     stop_sending=True, final=True
#                 )

#             if not is_live:
#                 return jsonify(success=True, message=status)

#             # =================================================================
#             # LIVENESS PASSED
#             # =================================================================

#             if sess.get('liveness_complete_time') is None:
#                 sess['liveness_complete_time'] = time.time()
#                 dur = sess['liveness_complete_time'] - sess['first_frame_time']
#                 logger.info(f"✅ Liveness passed for {cid} in {dur:.2f}s")

#             if not should_recompute_embedding(cid):
#                 return jsonify(success=True, message="Finalizing...")

#             face_for_embedding = face_crop

#             last_physics = sess.get('last_physics')
#             if last_physics and last_physics.get('all_landmarks'):
#                 try:
#                     lm                = last_physics['all_landmarks']
#                     bx, by, bw_, bh_  = metadata['bbox']

#                     left_eye = (
#                         ((lm[33].x  + lm[133].x) / 2.0) * bw_ + bx,
#                         ((lm[33].y  + lm[133].y) / 2.0) * bh_ + by,
#                     )
#                     right_eye = (
#                         ((lm[362].x + lm[263].x) / 2.0) * bw_ + bx,
#                         ((lm[362].y + lm[263].y) / 2.0) * bh_ + by,
#                     )

#                     aligned = align_face_for_arcface(frame, left_eye, right_eye)
                    
#                     if aligned is not None:
#                         face_for_embedding = aligned
#                 except Exception as align_err:
#                     logger.warning(f"Alignment failed for {cid}: {align_err} — using raw crop")

#             embedding, ok = extract_embedding_robust(face_for_embedding, normalize=True)

#             if not ok or embedding is None:
#                 sess['embedding_attempts'] += 1
#                 if sess['embedding_attempts'] > 12:
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="Face unclear - Try again",
#                         stop_sending=True, final=True
#                     )
#                 return jsonify(success=True, message="Processing face...")

#             # Validate embedding quality
#             emb_norm = float(np.linalg.norm(embedding))
#             emb_var  = float(np.var(embedding))
#             logger.debug(f"Embedding quality: norm={emb_norm:.4f}, var={emb_var:.6f}")
            
#             if emb_norm < _EMB_MIN_NORM or emb_var < _EMB_MIN_VAR:
#                 sess['embedding_attempts'] += 1
#                 if sess['embedding_attempts'] > 12:
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="Face unclear - Try again",
#                         stop_sending=True, final=True
#                     )
#                 return jsonify(success=True, message="Processing face...")

#             # ==================================================================
#             # LOGIN
#             # ==================================================================

#             if sess['type'] == 'login':
#                 stored_ids    = sess.get('stored_ids', [])
#                 stored_matrix = sess.get('stored_matrix')
#                 if not stored_ids or stored_matrix is None:
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="No users registered",
#                         stop_sending=True, final=True
#                     )

#                 scores     = np.dot(stored_matrix, embedding)
#                 best_idx   = int(np.argmax(scores))
#                 best_score = float(scores[best_idx])
#                 best_id    = stored_ids[best_idx]

#                 if has_login_spoof_risk(sess) or has_registration_spoof_risk(sess):
#                     sess['in_progress'] = False
#                     return jsonify(
#                         success=True, message="Spoof suspected - show live face",
#                         stop_sending=True, final=True
#                     )

#                 if sess.get("force_new_id", False):
#                     sess['in_progress'] = False
#                     sess["force_new_id"] = False
#                     logger.warning(f"Login rejected for {cid}: High spoof risk detected")
#                     return jsonify(
#                         success=True, message="Verification failed - show live face",
#                         stop_sending=True, final=True
#                     )

#                 if best_score >= STRICT_THRESHOLD:
#                     sess['in_progress'] = False
#                     total_time = time.time() - sess['start_time']
#                     logger.info(
#                         f"LOGIN SUCCESS: {cid} -> {best_id} "
#                         f"(confidence={best_score:.3f}, time={total_time:.2f}s)"
#                     )
#                     return jsonify(
#                         success=True, message="recognized",
#                         face_id=best_id, confidence=float(best_score),
#                         stop_sending=True, final=True
#                     )

#                 return jsonify(success=True, message=f"Verifying... {int(best_score * 100)}%")

#             # ==================================================================
#             # REGISTER
#             # ==================================================================

#             if has_registration_spoof_risk(sess):
#                 sess['in_progress'] = False
#                 return jsonify(
#                     success=True, message="Photo/Screen suspected - Registration blocked",
#                     stop_sending=True, final=True
#                 )

#             if sess.get("force_new_id", False):
#                 sess['in_progress'] = False
#                 sess["force_new_id"] = False
#                 logger.warning(f"Registration rejected for {cid}: High spoof risk detected")
#                 return jsonify(
#                     success=True, message="Liveness verification failed - try again",
#                     stop_sending=True, final=True
#                 )

#             sess['collected_embeddings'].append(embedding)
#             count = len(sess['collected_embeddings'])
#             logger.debug(f"Registration progress: {count}/{MAX_REGISTRATION_FRAMES}")

#             if count >= MAX_REGISTRATION_FRAMES:
#                 avg    = np.mean(sess['collected_embeddings'], axis=0)
#                 avg   /= np.linalg.norm(avg)
#                 duplicate_threshold = get_device_aware_duplicate_threshold(sess)

#                 # OLD:
#                 # is_dup, dup_id, sim = check_for_duplicate_vectorized(embedding)
#                 #
#                 # if is_dup:
#                 #     sess['in_progress'] = False
#                 #     logger.info(f"✅ DUPLICATE DETECTED: {cid} -> {dup_id} (similarity={sim:.3f})")
#                 #     return jsonify(
#                 #         success=True, message="User already exists",
#                 #         face_id=dup_id, confidence=float(sim),
#                 #         stop_sending=True, final=True
#                 #     )
#                 #
#                 # New flow:
#                 # Confirm duplicate only after averaging the captured registration
#                 # embeddings. Mobile and tablet cameras can produce noisier single
#                 # frames, so delaying this decision avoids false "same person"
#                 # matches for different users.
#                 is_dup, dup_id, sim = check_for_duplicate_vectorized(avg, threshold=duplicate_threshold)

#                 if is_dup:
#                     sess['in_progress'] = False
#                     logger.info(
#                         f"✅ DUPLICATE DETECTED: {cid} -> {dup_id} "
#                         f"(similarity={sim:.3f}, threshold={duplicate_threshold:.2f}, "
#                         f"device={sess.get('portable_client', sess.get('device'))}, "
#                         f"profile={sess.get('camera_profile', 'normal')})"
#                     )
#                     return jsonify(
#                         success=True, message="User already exists",
#                         face_id=dup_id, confidence=float(sim),
#                         stop_sending=True, final=True
#                     )

#                 # OLD:
#                 # When similarity was below the raised mobile duplicate threshold,
#                 # registration continued and saved a new ID even for the same face.
#                 if sim >= REGISTRATION_UNCERTAIN_THRESHOLD:
#                     sess['in_progress'] = False
#                     logger.warning(
#                         f"Registration paused for {cid}: possible existing user "
#                         f"(best_similarity={sim:.3f}, duplicate_threshold={duplicate_threshold:.2f}, "
#                         f"device={sess.get('portable_client', sess.get('device'))}, "
#                         f"profile={sess.get('camera_profile', 'normal')})"
#                     )
#                     return jsonify(
#                         success=True,
#                         message="Face looks similar to an existing user - try login or retry in even light",
#                         confidence=float(sim),
#                         stop_sending=True,
#                         final=True
#                     )

#                 new_id = generate_simple_face_id()
                
#                 # Save to database
#                 logger.info(f"💾 Saving to database: face_id={new_id}")
#                 insert_users(new_id, avg.astype(np.float32).tobytes())
                
#                 # Add to cache
#                 logger.info(f"📦 Adding to cache: face_id={new_id}")
#                 add_to_face_cache(new_id, avg)
                
#                 sess['in_progress'] = False
#                 total_time = time.time() - sess['start_time']
#                 logger.info(
#                     f"✅ REGISTRATION SUCCESS: {cid} -> {new_id} "
#                     f"(time={total_time:.2f}s, embeddings={count})"
#                 )
#                 return jsonify(
#                     success=True, message="registered",
#                     face_id=new_id, stop_sending=True, final=True
#                 )

#             return jsonify(success=True, message=f"Capturing... {count}/{MAX_REGISTRATION_FRAMES}")

#         finally:
#             if lock and lock.locked():
#                 lock.release()

#     except Exception as e:
#         logger.error(f"❌ Frame processing error for {cid}: {e}", exc_info=True)
#         if lock:
#             try:
#                 lock.release()
#             except Exception:
#                 pass
#         return jsonify(success=False, message=f"Error: {str(e)}")


# # --------------------------------------------------
# # ROUTES — UTILITIES
# # --------------------------------------------------

# @app.route("/api/stats", methods=["GET"])
# def get_stats():
#     try:
#         with CACHE_LOCK:
#             total_users = len(KNOWN_FACE_CACHE)
#         active_sessions = sum(1 for s in session_data.values() if s.get('in_progress', False))
#         return jsonify({
#             "success": True,
#             "total_users": total_users,
#             "active_sessions": active_sessions,
#             "session_count": len(session_data),
#             "thresholds": {"strict": STRICT_THRESHOLD, "duplicate": DUPLICATE_THRESHOLD},
#         })
#     except Exception as e:
#         logger.error(f"Stats error: {e}")
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/debug/cache-info", methods=["GET"])
# def debug_cache_info():
#     """
#     Debug endpoint to check cache status.
#     """
#     try:
#         with CACHE_LOCK:
#             cache_info = {
#                 "cache_exists": KNOWN_FACE_MATRIX is not None,
#                 "total_faces": len(KNOWN_FACE_CACHE),
#                 "face_ids": list(KNOWN_FACE_IDS),
#                 "matrix_shape": KNOWN_FACE_MATRIX.shape if KNOWN_FACE_MATRIX is not None else None,
#                 "cache_timestamp": CACHE_TIMESTAMP,
#                 "cache_age_seconds": round(time.time() - CACHE_TIMESTAMP, 2) if CACHE_TIMESTAMP > 0 else 0,
#             }
        
#         logger.info(f"Cache info requested: {cache_info}")
        
#         return jsonify({
#             "success": True,
#             "cache": cache_info
#         })
#     except Exception as e:
#         logger.error(f"Debug cache info error: {e}")
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/debug/test-duplicate/<face_id>", methods=["GET"])
# def debug_test_duplicate(face_id):
#     """
#     Debug endpoint to test duplicate detection.
#     """
#     try:
#         with CACHE_LOCK:
#             if face_id not in KNOWN_FACE_IDS:
#                 return jsonify({
#                     "success": False,
#                     "error": f"Face ID '{face_id}' not found",
#                     "available_ids": list(KNOWN_FACE_IDS)
#                 }), 404
            
#             idx = KNOWN_FACE_IDS.index(face_id)
#             target_embedding = KNOWN_FACE_CACHE[idx][1]
            
#             # Test duplicate detection
#             is_dup, dup_id, sim = check_for_duplicate_vectorized(target_embedding)
            
#             # Get all scores
#             scores = np.dot(KNOWN_FACE_MATRIX, target_embedding)
#             all_scores = [
#                 {
#                     "face_id": fid,
#                     "similarity": float(scores[i]),
#                     "is_duplicate": float(scores[i]) >= DUPLICATE_THRESHOLD
#                 }
#                 for i, fid in enumerate(KNOWN_FACE_IDS)
#             ]
#             all_scores = sorted(all_scores, key=lambda x: x['similarity'], reverse=True)
        
#         return jsonify({
#             "success": True,
#             "face_id": face_id,
#             "duplicate_detected": is_dup,
#             "duplicate_match": dup_id,
#             "best_similarity": float(sim),
#             "threshold": DUPLICATE_THRESHOLD,
#             "all_matches": all_scores
#         })
#     except Exception as e:
#         logger.error(f"Debug duplicate test error: {e}")
#         return jsonify({"success": False, "error": str(e)}), 500


# @app.route("/api/cache-refresh", methods=["POST"])
# def cache_refresh():
#     """
#     Manually refresh the cache from database.
#     """
#     try:
#         logger.info("📦 Manual cache refresh requested...")
#         initialize_face_cache()
        
#         with CACHE_LOCK:
#             total = len(KNOWN_FACE_CACHE)
        
#         return jsonify({
#             "success": True,
#             "message": f"Cache refreshed with {total} faces",
#             "total_faces": total
#         })
#     except Exception as e:
#         logger.error(f"Cache refresh error: {e}", exc_info=True)
#         return jsonify({"success": False, "error": str(e)}), 500


# # OLD:
# # No keep-alive route existed, but register.js calls /faceapi/api/keep_alive
# # and login.js calls /api/keep_alive during long/manual test sessions.
# @app.route("/api/keep_alive", methods=["GET"])
# @app.route("/faceapi/api/keep_alive", methods=["GET"])
# def keep_alive():
#     return jsonify(success=True, status="ok")


# @app.route("/faceapi/api/cleanup", methods=["POST"])
# def cleanup_idle_sessions():
#     """Remove sessions that have stopped sending frames (idle > 60 s)."""
#     now       = time.time()
#     to_delete = [
#         cid for cid, sess in session_data.items()
#         if now - sess.get('last_seen', now) > 60
#     ]
#     for cid in to_delete:
#         session_data.pop(cid, None)
#         session_locks.pop(cid, None)
#     if to_delete:
#         logger.info(f"🧹 Removed {len(to_delete)} idle session(s)")
#     return jsonify({"success": True, "removed": len(to_delete)})


# # --------------------------------------------------
# # ENTRY POINT
# # --------------------------------------------------

# if __name__ == "__main__":
#     logger.info("=" * 70)
#     logger.info("🚀 STARTING FLASK FACE AUTH SYSTEM")
#     logger.info("=" * 70)
    
#     logger.info("\n📦 INITIALIZING FACE CACHE FROM DATABASE...")
#     initialize_face_cache()
    
#     # Verify cache
#     with CACHE_LOCK:
#         loaded_count = len(KNOWN_FACE_CACHE)
#         has_matrix = KNOWN_FACE_MATRIX is not None
    
#     logger.info("\n" + "=" * 70)
#     logger.info("✅ STARTUP VERIFICATION")
#     logger.info("=" * 70)
    
#     if loaded_count > 0:
#         logger.info(f"✅ Cache loaded: {loaded_count} faces")
#         logger.info(f"✅ Duplicate detection: READY")
#         logger.info(f"✅ Matrix shape: {KNOWN_FACE_MATRIX.shape}")
#     else:
#         logger.warning(f"⚠️  Cache is EMPTY - first registration will create new ID")
#         logger.warning(f"⚠️  Duplicate detection: Will be available after first registration")
    
#     logger.info(f"\n✅ Configuration:")
#     logger.info(f"   Duplicate threshold: {DUPLICATE_THRESHOLD}")
#     logger.info(f"   Strict threshold: {STRICT_THRESHOLD}")
#     logger.info(f"   Max registration frames: {MAX_REGISTRATION_FRAMES}")
    
#     logger.info(f"\n🔗 DEBUG ENDPOINTS:")
#     logger.info(f"   GET  /debug/cache-info           → Check cache contents")
#     logger.info(f"   GET  /debug/test-duplicate/<id>  → Test duplicate detection")
#     logger.info(f"   POST /api/cache-refresh          → Refresh cache from DB")
#     logger.info(f"   GET  /api/stats                  → System statistics")
    
#     logger.info("\n" + "=" * 70)
#     logger.info("✅ SYSTEM READY - Listening on 0.0.0.0:5000")
#     logger.info("=" * 70 + "\n")
    
#     app.run(host="0.0.0.0", port=5000, threaded=True, debug=False)





####### This is the version 2.28

########## ######## This is the version K 2.28


from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from db import insert_users, get_all_face_embeddings, create_tables
from face_embedder import extract_embedding_robust
from face_auth import (
    Config,
    detect_face,
    check_liveness_production,
    get_performance_stats,
    align_face_for_arcface,
)
import base64
import numpy as np
import cv2
import time
import logging
import threading
from typing import Dict, Optional
from collections import deque

# --------------------------------------------------
# LOGGING SETUP
# --------------------------------------------------
logging.basicConfig(
    level=logging.DEBUG,  # Set to DEBUG for comprehensive logging
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# --------------------------------------------------
# FLASK APP SETUP
# --------------------------------------------------
app = Flask(__name__)
app.secret_key = "system_secure_key_x"
CORS(app)

create_tables()
# initialize_face_cache()



# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------
LAST_EMBEDDING    = {}
EMBEDDING_COOLDOWN = 0.25
STRICT_THRESHOLD  = 0.52
DUPLICATE_THRESHOLD = 0.40
PORTABLE_DUPLICATE_THRESHOLD = 0.58
LOW_QUALITY_DUPLICATE_BONUS = 0.03
FAR_FACE_DUPLICATE_BONUS = 0.02
# MAX_REGISTRATION_FRAMES = 2
MAX_REGISTRATION_FRAMES = 4
TOO_CLOSE_FACE_RATIO  = 0.26
TOO_CLOSE_STREAK_LIMIT = 2

KNOWN_FACE_CACHE  = []
KNOWN_FACE_IDS    = []
KNOWN_FACE_MATRIX = None
CACHE_LOCK        = threading.Lock()
CACHE_TIMESTAMP   = 0.0
session_data: Dict[str, Dict] = {}
session_locks: Dict[str, threading.Lock] = {}
_session_locks_guard = threading.Lock()
_id_counter = 0
_id_lock    = threading.Lock()

SESSION_TIMEOUT       = 45
QUALITY_FAIL_THRESHOLD = 25

_EMB_MIN_NORM = 0.50   
_EMB_MIN_VAR  = 2e-4


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def generate_simple_face_id() -> str:
    global _id_counter
    with _id_lock:
        _id_counter += 1
        return f"{int(time.time()*1000)}{_id_counter:04d}"


def get_session_lock(client_id: str) -> threading.Lock:
    with _session_locks_guard:
        if client_id not in session_locks:
            session_locks[client_id] = threading.Lock()
        return session_locks[client_id]


def reset_session_data() -> Dict:
    from face_auth import Config
    
    return {
        'in_progress':          False,
        'type':                 None,
        'final_response_sent':  False,
        'collected_embeddings': [],
        'stored_faces':         [],
        'stored_ids':           [],
        'stored_matrix':        None,
        'liveness_passed':      False,
        'liveness_start':       None,
        'frame_count':          0,
        'processed_frame_count': 0,
        'embedding_attempts':   0,
        'start_time':           time.time(),
        'spoof_detected':       False,
        'first_frame_time':     None,
        'liveness_complete_time': None,
        'bad_quality_count':    0,
        'last_success_time':    None,
        'last_seen':            time.time(),
        'blink_state':          'open',
        'blink_cnt':            0,
        'blink_frm':            0,
        'ai_h':                 deque(maxlen=Config.AI_HIST_LEN),
        'last_physics':         None,
        'too_close_streak':     0,
        'spoof_risk_level':     0,
        'force_new_id':         False,
    }


def decode_frame(frame_data: str) -> Optional[np.ndarray]:
    try:
        if not frame_data:
            return None
        if ',' in frame_data:
            frame_data = frame_data.split(',')[1]
        nparr = np.frombuffer(base64.b64decode(frame_data), np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if frame is None:
            return None
        

        h, w = frame.shape[:2]

        # if w > 800:
        if w > 800:
            scale = 800 / w
            frame = cv2.resize(frame, (int(w * scale), int(h * scale  )))
        return frame
    except Exception as e:
        logger.error(f"Frame decode error: {e}")
        return None


def should_recompute_embedding(client_id: str) -> bool:
    now  = time.time()
    last = LAST_EMBEDDING.get(client_id, 0)
    if now - last >= EMBEDDING_COOLDOWN:
        LAST_EMBEDDING[client_id] = now
        return True
    return False


# --------------------------------------------------
# CACHE MANAGEMENT
# --------------------------------------------------

def initialize_face_cache():
    """
    Initialize face cache from database with comprehensive logging and validation.
    """
    global KNOWN_FACE_CACHE, KNOWN_FACE_IDS, KNOWN_FACE_MATRIX, CACHE_TIMESTAMP
    with CACHE_LOCK:
        logger.info("=" * 70)
        logger.info("🔄 CACHE INITIALIZATION STARTED")
        logger.info("=" * 70)
        
        KNOWN_FACE_CACHE  = []
        KNOWN_FACE_IDS    = []
        KNOWN_FACE_MATRIX = None
        CACHE_TIMESTAMP   = time.time()

        try:
            users = get_all_face_embeddings()
            logger.info(f"📊 Database query returned {len(users) if users else 0} faces")
            
            if not users or len(users) == 0:
                logger.warning("⚠️  No faces found in database - empty cache initialized")
            else:
                for idx, (fid, emb_bytes) in enumerate(users):
                    try:
                        # Validate embedding bytes
                        if not emb_bytes or len(emb_bytes) == 0:
                            logger.error(f"❌ Face {fid}: Empty embedding bytes - skipped!")
                            continue
                        
                        # Reconstruct embedding from bytes
                        emb = np.frombuffer(emb_bytes, dtype=np.float32)
                        original_norm = float(np.linalg.norm(emb))
                        
                        if original_norm == 0:
                            logger.error(f"❌ Face {fid}: Zero-norm embedding - skipped!")
                            continue
                        
                        # Normalize
                        emb = emb / original_norm
                        
                        KNOWN_FACE_CACHE.append((fid, emb))
                        KNOWN_FACE_IDS.append(fid)
                        
                        logger.info(
                            f"✅ Loaded: face_id={fid}, "
                            f"embedding_shape={emb.shape}, original_norm={original_norm:.4f}"
                        )
                    except Exception as e:
                        logger.error(f"❌ Error loading face {fid}: {e}")
                        continue

                if KNOWN_FACE_CACHE:
                    KNOWN_FACE_MATRIX = np.stack([e for _, e in KNOWN_FACE_CACHE]).astype(np.float32)
                    logger.info(
                        f"✅ Cache matrix built: "
                        f"shape={KNOWN_FACE_MATRIX.shape}, faces={len(KNOWN_FACE_CACHE)}"
                    )
            
            logger.info("=" * 70)
            logger.info(f"✅ CACHE INITIALIZATION COMPLETE - {len(KNOWN_FACE_CACHE)} faces ready")
            logger.info("=" * 70)
            
        except Exception as e:
            logger.error(f"❌ CRITICAL: Cache initialization failed: {e}", exc_info=True)
            raise


initialize_face_cache()

def add_to_face_cache(face_id: str, embedding: np.ndarray):
    global KNOWN_FACE_MATRIX, CACHE_TIMESTAMP
    with CACHE_LOCK:
        n = np.linalg.norm(embedding)
        if n > 0:
            embedding = embedding / n
        KNOWN_FACE_CACHE.append((face_id, embedding))
        KNOWN_FACE_IDS.append(face_id)
        row = embedding.astype(np.float32)
        KNOWN_FACE_MATRIX = (
            np.expand_dims(row, axis=0)
            if KNOWN_FACE_MATRIX is None
            else np.vstack((KNOWN_FACE_MATRIX, row))
        )
        CACHE_TIMESTAMP = time.time()
        logger.info(
            f"✅ Added to cache: face_id={face_id}, "
            f"total_faces={len(KNOWN_FACE_CACHE)}, matrix_shape={KNOWN_FACE_MATRIX.shape}"
        )


def check_for_duplicate_vectorized(embedding: np.ndarray, threshold: Optional[float] = None):
    """
    Check for duplicate with validation and logging.
    """
    effective_threshold = float(DUPLICATE_THRESHOLD if threshold is None else threshold)

    with CACHE_LOCK:
        # Validate input
        if embedding is None or embedding.size == 0:
            logger.warning("⚠️  Duplicate check: Empty input embedding")
            return False, None, 0.0
        
        if KNOWN_FACE_MATRIX is None or not KNOWN_FACE_IDS:
            logger.warning(f"⚠️  Duplicate check: Cache empty (matrix={KNOWN_FACE_MATRIX is None}, ids={len(KNOWN_FACE_IDS)})")
            return False, None, 0.0
        
        # Validate cache integrity
        if KNOWN_FACE_MATRIX.shape[0] != len(KNOWN_FACE_IDS):
            logger.error(f"❌ CACHE CORRUPTION: matrix rows={KNOWN_FACE_MATRIX.shape[0]} but {len(KNOWN_FACE_IDS)} IDs!")
            return False, None, 0.0
        
        # Normalize input embedding
        input_norm = np.linalg.norm(embedding)
        if input_norm == 0:
            logger.error("❌ Duplicate check: Input embedding has zero norm!")
            return False, None, 0.0

        if input_norm < 0.4:
            return False, None, 0.0
        
        embedding = embedding / input_norm
        
        # Dimension check
        if KNOWN_FACE_MATRIX.shape[1] != embedding.shape[0]:
            logger.error(
                f"❌ Dimension mismatch: cache expects {KNOWN_FACE_MATRIX.shape[1]} "
                f"dimensions but got {embedding.shape[0]}"
            )
            return False, None, 0.0
        
        # Compare against all cached faces
        scores = np.dot(KNOWN_FACE_MATRIX, embedding)
        idx = int(np.argmax(scores))
        best_score = float(scores[idx])
        best_id = KNOWN_FACE_IDS[idx]



        logger.info(
            f"🔍 DUPLICATE CHECK: "
            f"input_norm={input_norm:.4f}, cache_size={len(KNOWN_FACE_IDS)}, "
            f"best_match={best_id}, similarity={best_score:.4f}, threshold={effective_threshold:.2f}"
        )
        

        if best_score >= effective_threshold:

            logger.debug(
                f"✅ DUPLICATE DETECTED: {best_id} "
                f"(similarity={best_score:.3f} >= {effective_threshold:.2f})"
            )

            matched_idxs = np.where(scores >= effective_threshold)[0]
            canonical_idx = idx
            if matched_idxs.size > 1:
                canonical_idx = min(
                    (int(i) for i in matched_idxs),
                    key=lambda i: str(KNOWN_FACE_IDS[i])
                )

            canonical_id = KNOWN_FACE_IDS[canonical_idx]
            canonical_score = float(scores[canonical_idx])
            logger.info(
                f"Canonical duplicate selected: {canonical_id} "
                f"(canonical_similarity={canonical_score:.3f}, "
                f"threshold={effective_threshold:.2f}, "
                f"best_match={best_id}, best_similarity={best_score:.3f})"
            )
            return True, canonical_id, canonical_score
        
        if best_score > 0.30:
            logger.debug(f"ℹ️  Near match: {best_id} (similarity={best_score:.3f})")
        
        return False, None, best_score


def get_device_aware_duplicate_threshold(sess: Optional[Dict]) -> float:
    """
    Use a stricter duplicate threshold for portable cameras and softer optics.
    This keeps registration stable across desktop, mobile, and tablet cameras
    without changing the liveness or spoof engines.
    """
    threshold = max(DUPLICATE_THRESHOLD, STRICT_THRESHOLD)

    if not sess:
        return threshold

    device = str(sess.get('portable_client', sess.get('device', 'desktop'))).lower()
    camera_profile = str(sess.get('camera_profile', 'normal')).lower()
    face_ratio = float(sess.get('last_face_ratio', 0.0))

    if device in ('mobile', 'tablet'):
        threshold = max(threshold, PORTABLE_DUPLICATE_THRESHOLD)

    if camera_profile in ('low_light', 'low_quality'):
        threshold += LOW_QUALITY_DUPLICATE_BONUS

    elif camera_profile == 'over_sharp':
        threshold += 0.0

    if bool(sess.get('far_face')) or face_ratio < 0.10:
        threshold += FAR_FACE_DUPLICATE_BONUS

    lighting = (sess.get("lighting_state") or {}).get("condition", "")
    if lighting in ("very_bright", "overexposed") or camera_profile == "overexposed" or sess.get("bright_mode"):
        # threshold -= 0.04
        threshold -= 0.02

    return min(max(threshold, DUPLICATE_THRESHOLD), 0.68)


def load_stored_faces(sess: Dict):
    global CACHE_TIMESTAMP
    with CACHE_LOCK:
        sess['stored_faces']  = list(KNOWN_FACE_CACHE)
        sess['stored_ids']    = list(KNOWN_FACE_IDS)
        sess['stored_matrix'] = None if KNOWN_FACE_MATRIX is None else KNOWN_FACE_MATRIX.copy()
        sess['cache_timestamp'] = CACHE_TIMESTAMP
    logger.info(f"📋 Loaded {len(sess['stored_ids'])} faces into session for duplicate checking")


def has_registration_spoof_risk(sess: Dict) -> bool:
    for key in ('photo_streak','screen_streak','replay_streak',
                'distance_photo_streak','phone_visible_photo_streak',
                'zoom_photo_streak','phone_motion_photo_streak',
                'low_light_photo_streak','low_light_rigid_phone_streak',
                'low_light_video_streak'):
        if int(sess.get(key, 0)) >= 2:
            return True
    if int(sess.get('raw_photo_streak', 0)) >= 3: return True
    if int(sess.get('screen_hits', 0))  >= 2:     return True
    if int(sess.get('replay_hits', 0))  >= 2:     return True
    return False


def has_login_spoof_risk(sess: Dict) -> bool:
    replay_score    = float((sess.get('last_replay_result') or {}).get('score', 0.0))
    replay_is_true  = bool((sess.get('last_replay_result') or {}).get('is_replay', False))
    screen_is_true  = bool((sess.get('last_screen_result') or {}).get('is_screen', False))
    blink_count     = int(sess.get('blink_count', 0))
    face_ratio      = float(sess.get('last_face_ratio', 0.0))
    replay_hits     = int(sess.get('replay_hits', 0))
    replay_streak   = int(sess.get('replay_streak', 0))
    screen_hits     = int(sess.get('screen_hits', 0))
    ll_video_streak = int(sess.get('low_light_video_streak', 0))
    loop_hits       = int(sess.get('loop_hits', 0))

    repeat_hist = list(sess.get('repeat_hamming_hist', []))
    repeat_hits = sum(1 for h in repeat_hist if float(h) < 0.020) if repeat_hist else 0

    if loop_hits >= 2:                                        return True
    if repeat_hits >= 3 and replay_score >= 45:               return True
    if (blink_count == 0 and (
            (replay_is_true and replay_streak >= 1 and replay_score >= 45) or
            (replay_hits >= 1 and replay_score >= 55) or
            (ll_video_streak >= 1 and replay_score >= 35) or
            (screen_is_true and screen_hits >= 1 and replay_score >= 35))):
        return True
    if face_ratio >= 0.20:
        if (replay_score >= 30 and
                (replay_is_true or replay_hits>=1 or replay_streak>=1 or loop_hits>=1 or repeat_hits>=2 or screen_is_true)):
            return True
        if blink_count == 0 and replay_score >= 25 and (replay_hits >= 1 or screen_hits >= 1):
            return True
    return False


# --------------------------------------------------
# ROUTES — PAGES
# --------------------------------------------------

@app.route("/")
def home():             return render_template("register.html")

@app.route("/register")
def register_page():    return render_template("register.html")

@app.route("/embed/camera")
def embed_camera():     return render_template("embed_camera.html")

@app.route("/login")
def login_page():       return render_template("login.html")


# --------------------------------------------------
# ROUTES — API INIT
# --------------------------------------------------

@app.route("/faceapi/api/init_register", methods=["POST"])
def init_register():
    try:
        cid = request.json.get("client_id")
        if not cid:
            return jsonify(success=False, error="No client ID"), 400
        
        logger.info(f"\n{'='*70}")
        logger.info(f"🔐 REGISTRATION INIT for client {cid}")
        logger.info(f"{'='*70}")
        
        with get_session_lock(cid):
            session_data[cid] = reset_session_data()
            session_data[cid]['in_progress'] = True
            session_data[cid]['type']        = 'register'
            
            # Load stored faces for duplicate checking
            load_stored_faces(session_data[cid])
            
            stored_count = len(session_data[cid]['stored_ids'])
        
        logger.info(
            f"✅ Registration session initialized:\n"
            f"   Client: {cid}\n"
            f"   Cache size: {stored_count} registered users\n"
            f"   Duplicate detection: {'READY' if stored_count > 0 else 'N/A (empty cache)'}"
        )
        logger.info(f"{'='*70}\n")
        
        return jsonify(success=True)
    except Exception as e:
        logger.error(f"❌ Init register error: {e}", exc_info=True)
        return jsonify(success=False, error=str(e)), 500


@app.route("/faceapi/api/init_login", methods=["POST"])
def init_login():
    try:
        cid = request.json.get("client_id")
        if not cid:
            return jsonify(success=False, error="No client ID"), 400
        with get_session_lock(cid):
            session_data[cid] = reset_session_data()
            session_data[cid]['in_progress'] = True
            session_data[cid]['type']        = 'login'
            load_stored_faces(session_data[cid])
        logger.info(
            f"🔍 Login initialized for client {cid} "
            f"({len(session_data[cid]['stored_ids'])} registered users)"
        )
        return jsonify(success=True)
    except Exception as e:
        logger.error(f"Init login error: {e}", exc_info=True)
        return jsonify(success=False, error=str(e)), 500



@app.route("/faceapi/api/process_frame", methods=["POST"])
def process_frame():
    cleanup_idle_sessions()

    cid  = "unknown"
    lock = None
    # sess["device"] = data.get("device", "desktop")
    try:
        data       = request.get_json(silent=True) or {}
        cid        = data.get("client_id", "unknown")
        frame_data = data.get("frame")

        sess = session_data.get(cid)
        if not sess or not sess.get('in_progress', False):
            return jsonify(success=True, stop_sending=True)


        client_device = str(data.get("device", "desktop")).lower()
        sess["portable_client"] = client_device

        if client_device in ("mobile", "tablet"):
            sess["device"] = "mobile"
            sess["mode"] = "mobile"
        else:
            sess["device"] = "desktop"
            sess["mode"] = "desktop"
            

        logger.info(f" Device detected: {sess['device']}")

        sess['last_seen'] = time.time()

        lock = get_session_lock(cid)
        if not lock.acquire(blocking=False):
            return jsonify(success=True, message="Processing...")

        try:
            sess = session_data.get(cid)
            if not sess or not sess['in_progress']:
                return jsonify(success=True, stop_sending=True)

            frame = decode_frame(frame_data)
            if frame is None:
                return jsonify(success=True, message="Invalid frame")

            if sess['first_frame_time'] is None:
                sess['first_frame_time'] = time.time()
                logger.info(f"▶️ First frame received for {cid}")

            face_crop, metadata = detect_face(frame, sess)


            if metadata is None:
                return jsonify({"status": "No "})

            face_ratio = metadata.get("face_ratio", 0)
            
            sess["last_face_ratio"] = face_ratio

            # Distance-based adjust

            if face_ratio > 0.08:
                sess["far_face"] = True
            else:
                sess["far_face"] = False    

            if face_crop is None or metadata is None:
                return jsonify(success=True, message=" ❌ No face detected")
            
            from face_embedder import normalize_lighting_advanced
            face_crop = normalize_lighting_advanced(face_crop)

            face_crop = cv2.resize(face_crop, (224, 224))

            from face_auth import analyze_lighting, enhance_for_lighting

            cond = analyze_lighting(face_crop, sess)
            face_crop = enhance_for_lighting(face_crop, cond)


            if "prev_frame" in sess:
                prev = sess["prev_frame"]

                if prev.shape == face_crop.shape:
                    face_crop = cv2.resize(face_crop, (prev.shape[1], prev.shape[0]))
                    
                diff = np.mean(cv2.absdiff(sess["prev_frame"], face_crop))

                if diff < 1.5:
                    sess["low_motion_frames"] = sess.get("low_motion_frames", 0) + 1

                else: 
                    sess["low_motion_frames"] = 0

            
            sess["prev_frame"] = face_crop

            # Reject replay/static frames

            # OLD:
            # if sess.get("low_motion_frames", 0) > 10:
            low_motion_limit = 18 if sess.get("device") == "mobile" else 10
            if sess.get("low_motion_frames", 0) > low_motion_limit:
                sess["in_progress"] = False

                return jsonify(
                    success=True,
                    message=" ❌ Possible replay attack detected",
                    stop_sending=True,
                    final=True
                )
            
            sess['last_face_ratio'] = float(metadata.get('face_ratio', 0.0))

            too_close = sess['last_face_ratio'] >= TOO_CLOSE_FACE_RATIO
            sess['too_close_streak'] = (sess.get('too_close_streak', 0) + 1) if too_close else 0
            if sess['too_close_streak'] >= TOO_CLOSE_STREAK_LIMIT:
                sess['in_progress'] = False
                logger.warning(
                    f"Too-close block for {cid}: "
                    f"face_ratio={sess['last_face_ratio']:.3f}"
                )
                return jsonify(
                    success=True,
                    message=" ❌ Too close to camera - move back",
                    stop_sending=True, final=True
                )

            from face_auth import detect_camera_profile

            profile = detect_camera_profile(face_crop)
            sess["camera_profile"] = profile

            #Adjust behavior

            if profile == "low_light":
                sess["low_light_mode"] = True
            
            elif profile == "overexposed":
                sess["bright_mode"] = True

            elif profile == "over_sharp":
                sess["relax_spoof"] = True


            # adjust_config_for_device(sess)

            is_live, status = check_liveness_production(face_crop, metadata, sess, frame)

            if sess.get('frame_count', 0) % 30 == 0:
                try:
                    ps = get_performance_stats(sess)
                    if ps:
                        logger.info(
                            f"📊 Performance [{cid}]: "
                            f"FPS={ps.get('fps',0):.1f}, "
                            f"Processing={ps.get('processing_fps',0):.1f}, "
                            f"Mode={ps.get('hardware_mode','unknown')}"
                        )
                except Exception as e:
                    logger.debug(f"Stats error: {e}")

            terminal_errors = [
                "timeout", "screen detected", "photo detected", "photo:",
                "fake", "spoof", "video replay", "unable to verify",
                "2d image", "very dark", "proper light", "no valid face",
            ]
            is_terminal = any(t in status.lower() for t in terminal_errors)
            

            if is_terminal or sess.get('spoof_detected', False):
                sess['in_progress']   = False
                sess['spoof_detected'] = True
                logger.warning(f"🚫 Spoof/Terminal for {cid}: {status}")
                return jsonify(
                    success=True, message=status, error=status,
                    stop_sending=True, final=True
                )

            if not is_live:
                return jsonify(success=True, message=status)

            # =================================================================
            # LIVENESS PASSED
            # =================================================================

            if sess.get('liveness_complete_time') is None:
                sess['liveness_complete_time'] = time.time()
                dur = sess['liveness_complete_time'] - sess['first_frame_time']
                logger.info(f"✅ Liveness passed for {cid} in {dur:.2f}s")

            if not should_recompute_embedding(cid):
                return jsonify(success=True, message="Finalizing...")

            face_for_embedding = face_crop

            last_physics = sess.get('last_physics')
            if last_physics and last_physics.get('all_landmarks'):
                try:
                    lm                = last_physics['all_landmarks']
                    bx, by, bw_, bh_  = metadata['bbox']

                    left_eye = (
                        ((lm[33].x  + lm[133].x) / 2.0) * bw_ + bx,
                        ((lm[33].y  + lm[133].y) / 2.0) * bh_ + by,
                    )
                    right_eye = (
                        ((lm[362].x + lm[263].x) / 2.0) * bw_ + bx,
                        ((lm[362].y + lm[263].y) / 2.0) * bh_ + by,
                    )

                    aligned = align_face_for_arcface(frame, left_eye, right_eye)
                    
                    if aligned is not None:
                        face_for_embedding = aligned
                except Exception as align_err:
                    logger.warning(f"Alignment failed for {cid}: {align_err} — using raw crop")

            embedding, ok = extract_embedding_robust(face_for_embedding, normalize=True)

            if not ok or embedding is None:
                sess['embedding_attempts'] += 1
                if sess['embedding_attempts'] > 12:
                    sess['in_progress'] = False
                    return jsonify(
                        success=True, message="Face unclear - Try again",
                        stop_sending=True, final=True
                    )
                return jsonify(success=True, message="Processing face...")

            # Validate embedding quality
            emb_norm = float(np.linalg.norm(embedding))
            emb_var  = float(np.var(embedding))
            logger.debug(f"Embedding quality: norm={emb_norm:.4f}, var={emb_var:.6f}")
            
            if emb_norm < _EMB_MIN_NORM or emb_var < _EMB_MIN_VAR:
                sess['embedding_attempts'] += 1
                if sess['embedding_attempts'] > 12:
                    sess['in_progress'] = False
                    return jsonify(
                        success=True, message="Face unclear - Try again",
                        stop_sending=True, final=True
                    )
                return jsonify(success=True, message="Processing face...")

            # ==================================================================
            # LOGIN
            # ==================================================================

            if sess['type'] == 'login':
                stored_ids    = sess.get('stored_ids', [])
                stored_matrix = sess.get('stored_matrix')
                if not stored_ids or stored_matrix is None:
                    sess['in_progress'] = False
                    return jsonify(
                        success=True, message="No users registered",
                        stop_sending=True, final=True
                    )

                scores     = np.dot(stored_matrix, embedding)
                best_idx   = int(np.argmax(scores))
                best_score = float(scores[best_idx])
                best_id    = stored_ids[best_idx]

                if has_login_spoof_risk(sess) or has_registration_spoof_risk(sess):
                    sess['in_progress'] = False
                    return jsonify(
                        success=True, message=" Spoof suspected - show live face",
                        stop_sending=True, final=True
                    )

                if sess.get("force_new_id", False):
                    sess['in_progress'] = False
                    sess["force_new_id"] = False
                    logger.warning(f"Login rejected for {cid}: High spoof risk detected")
                    return jsonify(
                        success=True, message="Verification failed - show live face",
                        stop_sending=True, final=True
                    )

                if best_score >= STRICT_THRESHOLD:
                    sess['in_progress'] = False
                    total_time = time.time() - sess['start_time']
                    logger.info(
                        f"LOGIN SUCCESS: {cid} -> {best_id} "
                        f"(confidence={best_score:.3f}, time={total_time:.2f}s)"
                    )
                    return jsonify(
                        success=True, message="recognized",
                        face_id=best_id, confidence=float(best_score),
                        stop_sending=True, final=True
                    )

                return jsonify(success=True, message=f"Verifying... {int(best_score * 100)}%")

            # ==================================================================
            # REGISTER
            # ==================================================================

            if has_registration_spoof_risk(sess):
                sess['in_progress'] = False
                return jsonify(
                    success=True, message="Photo/Screen suspected - Registration blocked",
                    stop_sending=True, final=True
                )

            if sess.get("force_new_id", False):
                sess['in_progress'] = False
                sess["force_new_id"] = False
                logger.warning(f"Registration rejected for {cid}: High spoof risk detected")
                return jsonify(
                    success=True, message=" ❌ Liveness verification failed - try again",
                    stop_sending=True, final=True
                )

            sess['collected_embeddings'].append(embedding)
            count = len(sess['collected_embeddings'])
            logger.debug(f"Registration progress: {count}/{MAX_REGISTRATION_FRAMES}")

            if count >= MAX_REGISTRATION_FRAMES:
                avg    = np.mean(sess['collected_embeddings'], axis=0)
                avg   /= np.linalg.norm(avg)
                duplicate_threshold = get_device_aware_duplicate_threshold(sess)

                is_dup, dup_id, sim = check_for_duplicate_vectorized(avg, threshold=duplicate_threshold)


                if is_dup:
                    sess['in_progress'] = False
                    
                    logger.info(
                        f" ✅ DUPLICATE DETECTED: {cid} -> {dup_id} "
                        f"(similarity={sim:.3f}, threshold={duplicate_threshold:.2f})"

                    )

                    return jsonify(
                        success="User already exists",
                        face_id=dup_id,
                        confidence=float(sim),
                        stop_sending=True, 
                        final=True
                    )

                # ========================================================================
                # SECONDARY SAFETY CHECKS FOR NEW REGISTRATION
                # =========================================================================

                safety_threshold = max(0.55, duplicate_threshold - 0.05)

                logger.warning(
                    f" Running secondary duplicate safety check "
                    f"(threshold={safety_threshold:.2f})"

                )

                safety_dup, safety_id, safety_sim = check_for_duplicate_vectorized(
                    avg,
                    threshold=safety_threshold
                )

                if safety_dup:
                    sess['in_progress'] = False

                    logger.warning(
                        f"⚠️  POSSIBLE SAME USER BLOCKED: "
                        f"{safety_sim} similarity={safety_sim:.3f}"
                    )

                    return jsonify(
                        success=True,
                        message=" ❌ Face partially matched. Move Closer and retry.",
                        face_id=safety_id,
                        confidence=float(safety_sim),
                        stop_sending=True,
                        final=True
                    )       
                
                # =================================================================
                # SAFE TO CREATE NEW USER
                # =================================================================

                new_id = generate_simple_face_id()

                
                # Save to database
                logger.info(f"💾 Saving to database: face_id={new_id}")
                insert_users(new_id, avg.astype(np.float32).tobytes())
                
                # Add to cache
                logger.info(f"📦 Adding to cache: face_id={new_id}")
                add_to_face_cache(new_id, avg)
                
                sess['in_progress'] = False
                total_time = time.time() - sess['start_time']
                logger.info(
                    f"✅ REGISTRATION SUCCESS: {cid} -> {new_id} "
                    f"(time={total_time:.2f}s, embeddings={count})"
                )
                return jsonify(
                    success=True, message="registered",
                    face_id=new_id, stop_sending=True, final=True
                )

            return jsonify(success=True, message=f"Capturing... {count}/{MAX_REGISTRATION_FRAMES}")

        finally:
            if lock and lock.locked():
                lock.release()

    except Exception as e:
        logger.error(f"❌ Frame processing error for {cid}: {e}", exc_info=True)
        if lock:
            try:
                lock.release()
            except Exception:
                pass
        return jsonify(success=False, message=f"Error: {str(e)}")


# --------------------------------------------------
# ROUTES — UTILITIES
# --------------------------------------------------

@app.route("/api/stats", methods=["GET"])
def get_stats():
    try:
        with CACHE_LOCK:
            total_users = len(KNOWN_FACE_CACHE)
        active_sessions = sum(1 for s in session_data.values() if s.get('in_progress', False))
        return jsonify({
            "success": True,
            "total_users": total_users,
            "active_sessions": active_sessions,
            "session_count": len(session_data),
            "thresholds": {"strict": STRICT_THRESHOLD, "duplicate": DUPLICATE_THRESHOLD},
        })
    except Exception as e:
        logger.error(f"Stats error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/debug/cache-info", methods=["GET"])
def debug_cache_info():
    """
    Debug endpoint to check cache status.
    """
    try:
        with CACHE_LOCK:
            cache_info = {
                "cache_exists": KNOWN_FACE_MATRIX is not None,
                "total_faces": len(KNOWN_FACE_CACHE),
                "face_ids": list(KNOWN_FACE_IDS),
                "matrix_shape": KNOWN_FACE_MATRIX.shape if KNOWN_FACE_MATRIX is not None else None,
                "cache_timestamp": CACHE_TIMESTAMP,
                "cache_age_seconds": round(time.time() - CACHE_TIMESTAMP, 2) if CACHE_TIMESTAMP > 0 else 0,
            }
        
        logger.info(f"Cache info requested: {cache_info}")
        
        return jsonify({
            "success": True,
            "cache": cache_info
        })
    except Exception as e:
        logger.error(f"Debug cache info error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/debug/test-duplicate/<face_id>", methods=["GET"])
def debug_test_duplicate(face_id):
    """
    Debug endpoint to test duplicate detection.
    """
    try:
        with CACHE_LOCK:
            if face_id not in KNOWN_FACE_IDS:
                return jsonify({
                    "success": False,
                    "error": f"Face ID '{face_id}' not found",
                    "available_ids": list(KNOWN_FACE_IDS)
                }), 404
            
            idx = KNOWN_FACE_IDS.index(face_id)
            target_embedding = KNOWN_FACE_CACHE[idx][1]
            
            # Test duplicate detection
            is_dup, dup_id, sim = check_for_duplicate_vectorized(target_embedding)
            
            # Get all scores
            scores = np.dot(KNOWN_FACE_MATRIX, target_embedding)
            all_scores = [
                {
                    "face_id": fid,
                    "similarity": float(scores[i]),
                    "is_duplicate": float(scores[i]) >= DUPLICATE_THRESHOLD
                }
                for i, fid in enumerate(KNOWN_FACE_IDS)
            ]
            all_scores = sorted(all_scores, key=lambda x: x['similarity'], reverse=True)
        
        return jsonify({
            "success": True,
            "face_id": face_id,
            "duplicate_detected": is_dup,
            "duplicate_match": dup_id,
            "best_similarity": float(sim),
            "threshold": DUPLICATE_THRESHOLD,
            "all_matches": all_scores
        })
    except Exception as e:
        logger.error(f"Debug duplicate test error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/cache-refresh", methods=["POST"])
def cache_refresh():
    """
    Manually refresh the cache from database.
    """
    try:
        logger.info("📦 Manual cache refresh requested...")
        initialize_face_cache()
        
        with CACHE_LOCK:
            total = len(KNOWN_FACE_CACHE)
        
        return jsonify({
            "success": True,
            "message": f"Cache refreshed with {total} faces",
            "total_faces": total
        })
    except Exception as e:
        logger.error(f"Cache refresh error: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/faceapi/api/cleanup", methods=["POST"])
def cleanup_idle_sessions():
    """Remove sessions that have stopped sending frames (idle > 60 s)."""
    now       = time.time()
    to_delete = [
        cid for cid, sess in session_data.items()
        if now - sess.get('last_seen', now) > 60
    ]
    for cid in to_delete:
        session_data.pop(cid, None)
        session_locks.pop(cid, None)
    if to_delete:
        logger.info(f"🧹 Removed {len(to_delete)} idle session(s)")
    return jsonify({"success": True, "removed": len(to_delete)})


# --------------------------------------------------
# ENTRY POINT
# --------------------------------------------------

if __name__ == "__main__":
    logger.info("=" * 70)
    logger.info("🚀 STARTING FLASK FACE AUTH SYSTEM")
    logger.info("=" * 70)
    
    logger.info("\n📦 INITIALIZING FACE CACHE FROM DATABASE...")
    initialize_face_cache()
    
    # Verify cache
    with CACHE_LOCK:
        loaded_count = len(KNOWN_FACE_CACHE)
        has_matrix = KNOWN_FACE_MATRIX is not None
    
    logger.info("\n" + "=" * 70)
    logger.info("✅ STARTUP VERIFICATION")
    logger.info("=" * 70)
    
    if loaded_count > 0:
        logger.info(f"✅ Cache loaded: {loaded_count} faces")
        logger.info(f"✅ Duplicate detection: READY")
        logger.info(f"✅ Matrix shape: {KNOWN_FACE_MATRIX.shape}")
    else:
        logger.warning(f"⚠️  Cache is EMPTY - first registration will create new ID")
        logger.warning(f"⚠️  Duplicate detection: Will be available after first registration")
    
    logger.info(f"\n✅ Configuration:")
    logger.info(f"   Duplicate threshold: {DUPLICATE_THRESHOLD}")
    logger.info(f"   Strict threshold: {STRICT_THRESHOLD}")
    logger.info(f"   Max registration frames: {MAX_REGISTRATION_FRAMES}")
    
    logger.info(f"\n🔗 DEBUG ENDPOINTS:")
    logger.info(f"   GET  /debug/cache-info           → Check cache contents")
    logger.info(f"   GET  /debug/test-duplicate/<id>  → Test duplicate detection")
    logger.info(f"   POST /api/cache-refresh          → Refresh cache from DB")
    logger.info(f"   GET  /api/stats                  → System statistics")
    
    logger.info("\n" + "=" * 70)
    logger.info("✅ SYSTEM READY - Listening on 0.0.0.0:5000")
    logger.info("=" * 70 + "\n")
    
    app.run(host="0.0.0.0", port=5000, threaded=True, debug=False)

