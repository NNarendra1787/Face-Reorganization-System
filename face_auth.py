# import cv2
# import numpy as np
# import time
# import mediapipe as mp
# import threading
# from collections import deque
# from concurrent.futures import ThreadPoolExecutor
# import multiprocessing
# import os
# import logging

# logger = logging.getLogger(__name__)

# import onnxruntime as ort

# # ══════════════════════════════════════════════════════════════════════════════
# # MiniFASNet  load
# # ══════════════════════════════════════════════════════════════════════════════
# _SPOOF_MODEL_PATH = "./models/MiniFASNetV2.onnx"

# try:
#     if os.path.exists(_SPOOF_MODEL_PATH):
#         _so = ort.SessionOptions()
#         _so.intra_op_num_threads   = 2
#         _so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
#         spoof_session     = ort.InferenceSession(
#             _SPOOF_MODEL_PATH, sess_options=_so,
#             providers=["CPUExecutionProvider"])
#         _SPOOF_INPUT_NAME = spoof_session.get_inputs()[0].name
#         logger.info("✅ MiniFASNet loaded")
#     else:
#         logger.warning("⚠️  MiniFASNet not found — AI vote disabled")
#         spoof_session     = None
#         _SPOOF_INPUT_NAME = None
# except Exception as _e:
#     logger.error(f"MiniFASNet load error: {_e}")
#     spoof_session     = None
#     _SPOOF_INPUT_NAME = None

# # ══════════════════════════════════════════════════════════════════════════════
# # Hardware
# # ══════════════════════════════════════════════════════════════════════════════
# def _hw():
#     n = multiprocessing.cpu_count()
#     try:
#         import torch
#         if torch.cuda.is_available() and n >= 4:
#             return "high_performance"
#     except Exception:
#         pass
#     return "desktop" if n >= 4 else "embedded"

# HARDWARE_MODE  = _hw()
# WORKER_THREADS = {"high_performance": 3, "desktop": 2, "embedded": 1}[HARDWARE_MODE]
# executor       = ThreadPoolExecutor(max_workers=WORKER_THREADS)

# # ══════════════════════════════════════════════════════════════════════════════
# # MediaPipe
# # ══════════════════════════════════════════════════════════════════════════════
# _mp_lock    = threading.Lock()
# face_detector = mp.solutions.face_detection.FaceDetection(
#     model_selection=0, min_detection_confidence=0.45)
# face_mesh     = mp.solutions.face_mesh.FaceMesh(
#     static_image_mode=False, max_num_faces=1,
#     refine_landmarks=False,
#     min_detection_confidence=0.45, min_tracking_confidence=0.45)

# # ══════════════════════════════════════════════════════════════════════════════
# # Config
# # ══════════════════════════════════════════════════════════════════════════════
# class Config:
#     MIN_FACE_SIZE       = 70
#     # MIN_FACE_SIZE       = 50
#     MIN_BRIGHTNESS      = 8

#     GLOBAL_TIMEOUT      = 15.0
#     MAX_VERIFY_TIME     = 10.0
#     MIN_VERIFY_TIME     = 0.5          
#     REQUIRED_FRAMES     = 6  # Kept at 6 to ensure 2D math arrays fill properly

#     MIN_MOTION_THR      = 0.0007       
#     MICRO_FRAMES_MIN    = 4
#     MICRO_CONSISTENCY   = 0.18         
#     MICRO_VAR_LO        = 0.00004
#     MICRO_VAR_HI        = 0.028

#     PARALLAX_THR        = 0.0018
#     YAW_THR             = 0.028
#     FISHEYE_THR         = 0.0010
#     ASYM_THR            = 0.006
#     STRONG_3D_THR       = 0.006

#     LINEARITY_CORR      = 0.997
#     LINEARITY_ERR_MAX   = 0.0002

#     PHOTO_SCORE_THR     = 58
#     SCREEN_SCORE_THR    = 55   
#     REPLAY_SCORE_THR    = 55   
    
#     PHOTO_MIN_IND       = 3
#     GLOSSY_CNT_THR      = 2
#     PRINTER_FREQ_THR    = 0.17
#     MOIRE_THR           = 0.15

#     ACCEPT_SCORE        = 55           
#     REVIEW_SCORE        = 35
#     EARLY_ACCEPT_SCORE  = 80           

#     AI_MIN_ELAPSED      = 4.0
#     AI_HIST_LEN         = 12
#     AI_AVG_THRESHOLD    = 0.05         
#     AI_MIN_HEURISTICS   = 2
    
#     # FIX #2, #6: Increased zoom thresholds to prevent false positives
#     # from normal user movements like leaning back or slight head tilts
#     ZOOM_SC_CHANGE      = 0.25  # was 0.18: increased from 18% to 25%
#     ZOOM_SC_CONSIST     = 0.78  # was 0.72: increased from 72% to 78%
#     ZOOM_YAW_SPAN       = 0.020  # was 0.035: decreased from 3.5° to 2.0° (stricter)
#     ZOOM_EYE_SPAN       = 0.012  # was 0.016: decreased from 1.6% to 1.2%
#     ZOOM_FISH_SPAN      = 0.005  # was 0.007: decreased from 0.7% to 0.5%

#     EXTREME_DARK_FRAMES = 3
#     NO_FACE_FRAMES      = 45

#     MIN_LIVE_CUES       = 1            

#     DIST_USER_THR           = 0.15
#     DIST_PHOTO_BAND_MIN     = 0.05
#     DIST_PHOTO_BAND_MAX     = 0.18
#     DIST_PHOTO_VOTES        = 2
#     DIST_PHONE_BAND_MIN     = 0.015
#     DIST_PHONE_BAND_MAX     = 0.060
#     DIST_PHONE_VOTES        = 2

#     SIDE_DIFF_THR       = 52.0
#     BACKLIGHT_THR       = 24.0
#     MIN_LOCAL_CONTR     = 16.0
#     MIN_DYN_RANGE       = 24.0
#     OVEREXP_BRIGHT      = 228
#     OVEREXP_CONTR_MAX   = 28

#     # FRAME_SKIP          = 1
#     FRAME_SKIP          = 2

#     ENABLE_CACHE        = True
#     # SPOOF_EVERY_N       = 2
#     SPOOF_EVERY_N       = 3
    
#     # FIX #7: Minimum AI history for reliable averaging (prevent single-frame glitches)
#     AI_MIN_SAMPLES_EARLY_ACCEPT = 3  # Require at least 3 AI samples before early accept


# def get_runtime_profile(sess):
#     """
#     Runtime tuning layer for different camera/network conditions.
#     This does not replace the core liveness/spoof/lighting logic; it only
#     adapts timing and frame-budget requirements for slower mobile/tablet flows.
#     """
#     device = str((sess or {}).get("portable_client", (sess or {}).get("device", "desktop"))).lower()
#     is_portable = device in ("mobile", "tablet")

#     return {
#         "global_timeout": 26.0 if is_portable else Config.GLOBAL_TIMEOUT,
#         "frame_skip": 1 if is_portable else Config.FRAME_SKIP,
#         "required_frames": 4 if is_portable else Config.REQUIRED_FRAMES,
#         "spoof_every_n": 2 if is_portable else Config.SPOOF_EVERY_N,
#     }

# # ══════════════════════════════════════════════════════════════════════════════
# # Face detection
# # ══════════════════════════════════════════════════════════════════════════════
# def detect_face(frame, sess=None):
#     if frame is None or frame.size == 0:
#         return None, None
#     if sess and Config.ENABLE_CACHE and "last_bbox" in sess:
#         if sess.get("frames_since_det", 99) < 3:
#             sess["frames_since_det"] += 1
#             x, y, bw, bh = sess["last_bbox"]
#             H, W, _ = frame.shape
#             if 0 <= x < W and 0 <= y < H and x+bw <= W and y+bh <= H:
#                 fc = frame[y:y+bh, x:x+bw]
#                 try:
#                     fc = cv2.resize(fc, (256, 256))
#                     return fc, {"bbox": (x,y,bw,bh),
#                                 "center": (x+bw//2, y+bh//2),
#                                 "size": max(bw,bh),
#                                 "face_ratio": (bw*bh)/(H*W)}
#                 except Exception:
#                     pass

#     rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
#     with _mp_lock:
#         res = face_detector.process(rgb)
#     if not res.detections:
#         if sess: sess["frames_since_det"] = 0
#         return None, None

#     bb = res.detections[0].location_data.relative_bounding_box
#     H, W, _ = frame.shape
#     x  = max(0, int(bb.xmin * W));    y  = max(0, int(bb.ymin * H))
#     bw = min(int(bb.width  * W), W-x); bh = min(int(bb.height * H), H-y)


    
#     # if bw < Config.MIN_FACE_SIZE or bh < Config.MIN_FACE_SIZE:
#     #     if sess: sess["frames_since_det"] = 0
#     #     return None, None

#     min_face = 70 

#     if sess and sess.get("device") == "mobile":
#         min_face = 45 if sess.get("far_face") else 60

#     if bw < min_face or bh < min_face:
#         if sess: sess["frames_since_det"] = 0
#         return None, None

#     if sess:
#         sess["last_bbox"]       = (x, y, bw, bh)
#         sess["frames_since_det"]= 0

#     fc = frame[y:y+bh, x:x+bw]
#     try:
#         fc = cv2.resize(fc, (256, 256))
#     except Exception:
#         return None, None
#     return fc, {"bbox": (x,y,bw,bh), "center": (x+bw//2,y+bh//2),
#                 "size": max(bw,bh), "face_ratio": (bw*bh)/(H*W)}

# # ══════════════════════════════════════════════════════════════════════════════
# # Lighting
# # ══════════════════════════════════════════════════════════════════════════════
# def analyze_lighting(face, sess=None):
#     gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
#     H, W = gray.shape
#     br   = float(np.mean(gray))
#     co   = float(np.std(gray))
#     dy   = float(np.percentile(gray, 90) - np.percentile(gray, 10))
#     sd   = abs(float(np.mean(gray[:, :max(1,W//2)])) - float(np.mean(gray[:, max(1,W//2):])))
#     b    = max(8, min(H,W)//10)
#     ctr  = gray[b:H-b, b:W-b] if (H-2*b)>8 and (W-2*b)>8 else gray
#     bm   = np.ones_like(gray, dtype=np.uint8)
#     if ctr.shape != gray.shape: bm[b:H-b, b:W-b] = 0
#     bv   = gray[bm==1]
#     bdelta = float(np.mean(bv) if bv.size else br) - float(np.mean(ctr))
#     sr   = sd >= Config.SIDE_DIFF_THR  and co >= 12 and dy >= 18
#     br2  = bdelta >= Config.BACKLIGHT_THR and br < 145 and co >= 10
#     ov   = br >= Config.OVEREXP_BRIGHT and co <= Config.OVEREXP_CONTR_MAX
#     if sess is not None:
#         sess["side_s"] = (sess.get("side_s",0)+1) if sr  else 0
#         sess["back_s"] = (sess.get("back_s",0)+1) if br2 else 0
#         is_side = sess["side_s"] >= 2
#         is_back = sess["back_s"] >= 2
#     else:
#         is_side = sr; is_back = br2
#     if   ov:       cond = "overexposed"
#     elif is_back:  cond = "backlit"
#     elif is_side:  cond = "side_lit"
#     elif br < 40:  cond = "very_dark"
#     elif br < 80:  cond = "dark"
#     elif br < 160: cond = "normal"
#     elif br < 220: cond = "bright"
#     else:          cond = "very_bright"
#     if sess is not None:
#         sess["lighting_state"] = {"condition": cond, "brightness": br,
#                                   "contrast": co, "dynamic_range": dy,
#                                   "is_side_lit": is_side, "is_backlit": is_back,
#                                   "is_overexposed": ov, "border_delta": bdelta}
#     return cond

# def enhance_for_lighting(face, cond):
#     if cond in ("very_dark", "dark", "backlit"):
#         lab = cv2.cvtColor(face, cv2.COLOR_BGR2LAB)
#         l, a, b = cv2.split(lab)
#         clip = 3.2 if cond in ("very_dark","backlit") else 2.4
#         l    = cv2.createCLAHE(clipLimit=clip, tileGridSize=(8,8)).apply(l)
#         enh  = cv2.cvtColor(cv2.merge([l,a,b]), cv2.COLOR_LAB2BGR)
#         g    = 1.35 if cond in ("backlit","very_dark") else 1.20
#         lut  = np.array([((i/255)**(1/g))*255 for i in range(256)], dtype=np.uint8)
#         return cv2.LUT(enh, lut)
#     if cond in ("overexposed", "very_bright"):
#         g   = 0.60 if cond == "overexposed" else 0.75
#         lut = np.array([((i/255)**g)*255 for i in range(256)], dtype=np.uint8)
#         dk  = cv2.LUT(face, lut)
#         lab = cv2.cvtColor(dk, cv2.COLOR_BGR2LAB)
#         l, a, b = cv2.split(lab)
#         l   = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8,8)).apply(l)
#         return cv2.cvtColor(cv2.merge([l,a,b]), cv2.COLOR_LAB2BGR)
#     return face

# def check_face_quality(face, cond, sess=None):
#     gray  = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
#     br    = float(np.mean(gray))
#     co    = float(np.std(gray))
#     dy    = float(np.percentile(gray,90) - np.percentile(gray,10))
#     thr   = {"very_dark":0.7,"dark":0.8,"normal":1.2,"bright":1.3,
#              "very_bright":1.4,"overexposed":0.6,"side_lit":0.9,"backlit":0.7}
#     ms    = thr.get(cond, 1.2)
#     sh    = float(cv2.Laplacian(gray, cv2.CV_64F).var())
#     if sh < ms and cond in ("very_dark","dark","backlit","side_lit","overexposed"):
#         eq = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8)).apply(gray)
#         sh = max(sh, float(cv2.Laplacian(eq, cv2.CV_64F).var()))
#     if sh < ms:
#         return False, "Focus camera or clean lens"
#     if cond == "overexposed":
#         return True, "Good"
#     minb = Config.MIN_BRIGHTNESS
#     if cond in ("very_dark","dark","side_lit","backlit"):
#         if co >= Config.MIN_LOCAL_CONTR and dy >= Config.MIN_DYN_RANGE:
#             minb = 5
#     if br < minb:
#         return False, "Too dark"
#     return True, "Good"

# # ══════════════════════════════════════════════════════════════════════════════
# # Heuristic anti-spoof detectors
# # ══════════════════════════════════════════════════════════════════════════════
# def _detect_photo(face_crop, sess):

#     if sess.get("relax_spoof"):
#         return {"score" : 0, "is_photo": False, "reasons": []}


#     score = 0; reasons = []; cfs = []
#     gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
#     sess.setdefault("photo_dets", deque(maxlen=10))

#     _, br = cv2.threshold(gray, 228, 255, cv2.THRESH_BINARY)
#     cnts, _ = cv2.findContours(br, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#     gs = [cv2.contourArea(c) for c in cnts
#           if 15 < cv2.contourArea(c) < 1000 and cv2.arcLength(c,True) > 0 and
#           4*np.pi*cv2.contourArea(c)/(cv2.arcLength(c,True)**2) > 0.3]
#     if len(gs) >= Config.GLOSSY_CNT_THR:
#         score += 30; reasons.append("glossy"); cfs.append(0.8)

#     hch = cv2.cvtColor(face_crop, cv2.COLOR_BGR2HSV)[:,:,0]
#     mag = np.abs(np.fft.fftshift(np.fft.fft2(hch)))
#     r, c = hch.shape; cr, cc = r//2, c//2
#     mk  = np.zeros((r,c), dtype=np.uint8)
#     cv2.circle(mk,(cc,cr),75,1,-1); cv2.circle(mk,(cc,cr),6,0,-1)
#     pr  = float(np.sum(mag*mk))/(float(np.sum(mag))+1e-6)
    
#     # if pr > Config.PRINTER_FREQ_THR:
#     #     score += 40; reasons.append("printer"); cfs.append(0.85)

#     thr = Config.PRINTER_FREQ_THR

#     # Adjust for mobile cameras

#     if sess.get("device") == "mobile":
#         thr += 0.05 # increase tolerance for mobile cameras

#     if pr > thr:
#         score += 40; reasons.append("printer"); cfs.append(0.85)

    

#     lap = cv2.Laplacian(gray, cv2.CV_64F)
#     tv, tu = np.var(lap), np.std(lap)
#     if 35 < tv < 400 and 7 < tu < 28:
#         score += 25; reasons.append("paper_tex"); cfs.append(0.7)

#     edges = cv2.Canny(gray, 40, 140)
#     if "prev_edges" in sess:
#         ec = float(np.sum(cv2.absdiff(edges,sess["prev_edges"])>0)) / edges.size
#         # if ec < 0.035:  
#         #     score += 25; reasons.append("static_edges"); cfs.append(0.80)

#         thr_ec = 0.035

#         if sess.get("device") == "mobile":
#             thr_ec += 0.015 # increase tolerance for mobile cameras

#         if sess.get("far_face"):
#             thr_ec += 0.02

#         if ec < thr_ec:  
#             score += 25; reasons.append("static_edges"); cfs.append(0.80)    
#     sess["prev_edges"] = edges.copy()

#     hf = cv2.cvtColor(face_crop, cv2.COLOR_BGR2HSV)
#     if np.std(hf[:,:,0]) < 15 and np.std(hf[:,:,1]) < 20:
#         score += 20; reasons.append("flat_color"); cfs.append(0.6)

#     sess["photo_dets"].append({"s": score, "n": len(reasons)})
#     if len(sess["photo_dets"]) >= 5:
#         sc_arr = [d["s"] for d in sess["photo_dets"]]
#         if np.mean(sc_arr) > 45 and np.std(sc_arr) < 15:
#             score += 20; reasons.append("consistent"); cfs.append(0.9)

#     ac = float(np.mean(cfs)) if cfs else 0.0
#     is_photo = (
#         (score >= 100 and len(reasons) >= 4 and ac >= 0.82) or
#         (score > Config.PHOTO_SCORE_THR and len(reasons) >= Config.PHOTO_MIN_IND and ac > 0.55)
#     )

#     if sess.get("far_face"):
#         score *= 0.7

#     return {"score": score, "is_photo": is_photo, "reasons": reasons,
#             "indicator_count": len(reasons), "confidence": ac, "printer_ratio": pr}

# def _detect_screen(face_crop, sess):

#     if sess.get("relax_spoof"):
#         return {"score": 0, "is_photo": False, "reasons": []} 


#     score = 0; reasons = []
#     gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    
#     _, bright = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY)
#     bright_pixels = np.sum(bright > 0)
#     if bright_pixels > 800: 
#         score += 25; reasons.append("screen_glare")

#     mag   = np.abs(np.fft.fftshift(np.fft.fft2(gray)))
#     rows, cols = gray.shape; cr, cc = rows//2, cols//2
#     mh    = np.zeros((rows,cols), dtype=np.uint8)
#     cv2.circle(mh,(cc,cr),100,1,-1); cv2.circle(mh,(cc,cr),60,0,-1)
#     mr    = float(np.sum(mag*mh))/(float(np.sum(mag))+1e-6)
    
#     if mr > Config.MOIRE_THR:
#         score += 40; reasons.append("moire")
#     if score > 35:
#         ac = cv2.matchTemplate(gray, gray[1:,1:], cv2.TM_CCOEFF_NORMED)
#         if np.max(ac) > 0.98:
#             score += 30; reasons.append("pixel_grid")
            
#     if "prev_scr_br" in sess:
#         bd = abs(float(np.mean(gray)) - sess["prev_scr_br"])
#         if 2.0 < bd < 5.0:
#             sess["flicker"] = sess.get("flicker",0)+1
#             if sess["flicker"] > 8:
#                 score += 25; reasons.append("flicker")
                
#     rp = np.mean(gray.astype(np.float32), axis=1); rp -= np.mean(rp)
#     if rp.size > 8:
#         sp = np.abs(np.fft.rfft(rp))
#         if sp.size > 3:
#             hf = sp[3:]
#             if float(np.max(hf))/(float(np.mean(hf))+1e-6) > 3.8:
#                 score += 25; reasons.append("banding")
                
#     sess["prev_scr_br"] = float(np.mean(gray))
#     is_screen = score >= Config.SCREEN_SCORE_THR and len(reasons) >= 2
#     return {"score": score, "is_screen": is_screen, "reasons": reasons, "moire": mr}

# def _detect_replay(face_crop, sess):
#     score = 0; reasons = []
#     gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
#     bv = [np.var(gray[i:i+8,j:j+8]) for i in range(0,gray.shape[0]-8,8) for j in range(0,gray.shape[1]-8,8)]
#     if np.std(bv) < 60:
#         score += 30; reasons.append("compression")
#     if "prev_rep" in sess:
#         mm = float(np.mean(cv2.absdiff(gray, sess["prev_rep"])))
#         sess.setdefault("mot_h", deque(maxlen=10)).append(mm)
#         if len(sess["mot_h"]) >= 10:
#             if np.var(list(sess["mot_h"])) < 2.0:
#                 score += 35; reasons.append("smooth_motion")
#             ma = np.array(sess["mot_h"], dtype=np.float32) - np.mean(sess["mot_h"])
#             dn = float(np.sum(ma*ma))+1e-6
#             for lag in (2,3,4,5):
#                 if ma.size>lag and float(np.sum(ma[:-lag]*ma[lag:]))/dn > 0.82:
#                     score += 25; reasons.append("periodic"); break
#     sm   = cv2.resize(gray,(24,24),interpolation=cv2.INTER_AREA)
#     sig  = (sm > float(np.median(sm))).astype(np.uint8).flatten()
#     sess.setdefault("rep_sigs", deque(maxlen=30)).append(sig)
#     lh = False
#     if len(sess["rep_sigs"]) >= 14:
#         lh = min((float(np.mean(sig != sess["rep_sigs"][-1-lg]))
#                   for lg in (6,7,8,9,10,11,12) if len(sess["rep_sigs"])>lg),
#                  default=1.0) < 0.055
#     sess["loop_hits"] = (sess.get("loop_hits",0)+1) if lh else max(0,sess.get("loop_hits",0)-1)
#     if sess["loop_hits"] >= 2:
#         score += 45; reasons.append("loop")
#     if "prev_sig" in sess:
#         sess.setdefault("ham_h", deque(maxlen=12)).append(float(np.mean(sig!=sess["prev_sig"])))
#         if len(sess["ham_h"])>=8 and sum(1 for h in sess["ham_h"] if h<0.020)>=4:
#             score += 30; reasons.append("frame_repeat")
#     sess["prev_sig"] = sig; sess["prev_rep"] = gray.copy()
#     is_r = (("loop" in reasons and ("frame_repeat" in reasons or "periodic" in reasons)) or
#             (score>=85 and len(reasons)>=2) or
#             (score>=Config.REPLAY_SCORE_THR and len(reasons)>=2))
#     return {"score": score, "is_replay": is_r, "reasons": reasons}

# # ══════════════════════════════════════════════════════════════════════════════
# # Landmarks & physics
# # ══════════════════════════════════════════════════════════════════════════════
# def extract_landmarks_and_physics(face_crop, bbox_size):
#     rgb = cv2.cvtColor(face_crop, cv2.COLOR_BGR2RGB)
#     with _mp_lock:
#         res = face_mesh.process(rgb)
#     if not res.multi_face_landmarks:
#         return None
#     lm   = res.multi_face_landmarks[0].landmark
#     H, W = face_crop.shape[:2]
#     nt   = np.array([lm[1].x, lm[1].y])
#     lc   = np.array([lm[234].x, lm[234].y])
#     rc   = np.array([lm[454].x, lm[454].y])
#     fw   = np.linalg.norm(lc - rc)
#     nw   = np.linalg.norm(np.array([lm[49].x,lm[49].y]) - np.array([lm[279].x,lm[279].y]))

#     def _ear(idx):
#         v  = np.linalg.norm(np.array([lm[idx[1]].x*W,lm[idx[1]].y*H]) -
#                             np.array([lm[idx[5]].x*W,lm[idx[5]].y*H]))
#         he = np.linalg.norm(np.array([lm[idx[0]].x*W,lm[idx[0]].y*H]) -
#                             np.array([lm[idx[3]].x*W,lm[idx[3]].y*H]))
#         return v / (he + 1e-6)

#     el   = _ear([33,159,158,133,153,145])
#     er   = _ear([362,386,385,263,380,374])
#     lew  = np.linalg.norm(np.array([lm[33].x,lm[33].y]) - np.array([lm[133].x,lm[133].y]))
#     rew  = np.linalg.norm(np.array([lm[362].x,lm[362].y]) - np.array([lm[263].x,lm[263].y]))
#     asym = abs(np.linalg.norm(lc-nt)-np.linalg.norm(rc-nt)) / (fw+1e-6)
#     yaw  = (nt[0] - (lc[0]+rc[0])/2) / (fw+1e-6)

#     return {"nose": nt, "face_width": fw, "fisheye_ratio": nw/(fw+1e-6),
#             "eye_ratio": lew/(rew+1e-6), "ear_left": el, "ear_right": er,
#             "asymmetry": asym, "bbox_size": bbox_size, "yaw_estimate": yaw,
#             "all_landmarks": lm}

# def detect_blinks(sess, ear_l, ear_r):
#     """
#     FIX #2: Blink state is now properly initialized in app.py reset_session_data(),
#     so this function won't suffer from persistent state across sessions.
#     """
#     sess.setdefault("blink_state", "open")
#     sess.setdefault("blink_cnt",   0)
#     sess.setdefault("blink_frm",   0)
#     ear = (ear_l + ear_r) / 2.0
#     if sess["blink_state"] == "open":
#         if ear < 0.18: sess["blink_state"]="closing"; sess["blink_frm"]=1
#     else:
#         sess["blink_frm"] += 1
#         if ear >= 0.18:
#             if 1 <= sess["blink_frm"] <= 10: sess["blink_cnt"] += 1
#             sess["blink_state"]="open"; sess["blink_frm"]=0
#     return {"count": sess["blink_cnt"]}

# def detect_micro_movements(sess, physics):
#     sess.setdefault("micro_h",  deque(maxlen=20))
#     sess.setdefault("micro_d",  deque(maxlen=15))
#     lm = physics.get("all_landmarks")
#     if not lm:
#         return {"has_micro": False, "consistency": 0.0, "raw_dets": 0}
#     nt = physics["nose"]
#     le = np.array([(lm[33].x+lm[133].x)/2, (lm[33].y+lm[133].y)/2])
#     re = np.array([(lm[362].x+lm[263].x)/2,(lm[362].y+lm[263].y)/2])
#     mc = np.array([(lm[61].x+lm[291].x)/2, (lm[61].y+lm[291].y)/2])
#     sess["micro_h"].append({"n":nt,"le":le,"re":re,"m":mc})
#     if len(sess["micro_h"]) < Config.MICRO_FRAMES_MIN:
#         return {"has_micro": False, "consistency": 0.0, "raw_dets": 0}
#     N  = np.array([h["n"]  for h in sess["micro_h"]])
#     LE = np.array([h["le"] for h in sess["micro_h"]])
#     RE = np.array([h["re"] for h in sess["micro_h"]])
#     M  = np.array([h["m"]  for h in sess["micro_h"]])
#     dets = []
#     if Config.MICRO_VAR_LO < np.var(np.diff(N[:,1])) < 0.026:
#         dets.append("breath")
#     all_p = np.concatenate([N,LE,RE,M])
#     mv = np.var(np.diff(all_p, axis=0))
#     if Config.MICRO_VAR_LO < mv < Config.MICRO_VAR_HI:
#         dets.append("tremor")
#     ec = (LE+RE)/2.0
#     if len(ec)>3 and np.sum(np.linalg.norm(np.diff(ec,axis=0),axis=1)>0.0003)>=1:
#         dets.append("saccade")
#     fc_pt = (N+M)/2.0
#     if 0.00003 < np.var(np.diff(fc_pt,axis=0)) < 0.016:
#         dets.append("nat_var")
#     ov = np.var(np.diff(N,axis=0))
#     ms2= np.linalg.norm(np.mean(np.diff(N,axis=0),axis=0))
#     if 0.00008 < ov < 0.015 and ms2 > 0.00008:
#         dets.append("movement")
#     sess["micro_d"].append(bool(dets))
#     cons = (float(np.mean(list(sess["micro_d"])))
#             if len(sess["micro_d"]) >= Config.MICRO_FRAMES_MIN else 0.0)
#     return {"has_micro": cons >= Config.MICRO_CONSISTENCY and bool(dets),
#             "consistency": cons, "raw_dets": len(dets)}

# def detect_biological_motion(sess, physics):
#     sess.setdefault("bio_h", deque(maxlen=12))
#     sess["bio_h"].append(physics["nose"])
#     if len(sess["bio_h"]) < 4:
#         return False
#     pts = np.array(sess["bio_h"])
#     vel = np.linalg.norm(np.diff(pts,axis=0),axis=1)
#     acc = np.diff(vel)
#     return float(np.std(vel)) > 0.00020 and float(np.std(acc)) > 0.00012

# def analyze_motion_state(sess, physics):
#     sess.setdefault("phys_h",  deque(maxlen=15))
#     sess.setdefault("tot_d",   0.0)
#     sess.setdefault("mot_det", False)
#     sess["phys_h"].append(physics)
#     runtime = get_runtime_profile(sess)
#     required_frames = int(runtime["required_frames"])
#     if len(sess["phys_h"]) > 1:
#         d = np.linalg.norm(physics["nose"] - sess["phys_h"][-2]["nose"])
#         sess["tot_d"] += d
#         if d > Config.MIN_MOTION_THR: sess["mot_det"] = True
#     # OLD:
#     # if len(sess["phys_h"]) < Config.REQUIRED_FRAMES:
#     if len(sess["phys_h"]) < required_frames:
#         return {"has_motion": sess["mot_det"], "sufficient": False, "disp": sess["tot_d"]}
#     s = sess["phys_h"][0]; e = sess["phys_h"][-1]
#     nm = np.linalg.norm(e["nose"]-s["nose"])
#     return {"has_motion": nm>Config.MIN_MOTION_THR or sess["mot_det"],
#             "sufficient": True, "disp": nm, "start": s, "end": e}

# def detect_3d_geometry(sess, ms, is_dist):
#     empty = {"rot": False, "zoom": False, "yaw": 0.0, "par": 0.0,
#              "fish": 0.0, "strong": False}
#     if not ms["sufficient"]: return empty
#     s = ms["start"]; e = ms["end"]
#     par  = abs(e["eye_ratio"] - s["eye_ratio"])
#     rot  = par >= Config.PARALLAX_THR
#     yaw  = abs(e["yaw_estimate"] - s["yaw_estimate"])
#     if yaw >= Config.YAW_THR: rot = True
#     adelta = max(abs(h["asymmetry"]-s["asymmetry"]) for h in sess["phys_h"])
#     if adelta >= Config.ASYM_THR: rot = True
#     fish = abs(e["fisheye_ratio"] - s["fisheye_ratio"])
#     zoom = fish >= Config.FISHEYE_THR or (is_dist and fish >= Config.FISHEYE_THR*0.6)
#     strong = (par > Config.STRONG_3D_THR or yaw > Config.YAW_THR*1.5
#               or fish > Config.FISHEYE_THR*2)
#     return {"rot": rot, "zoom": zoom, "yaw": yaw, "par": par, "fish": fish, "strong": strong}

# def detect_linearity(sess, ms):
#     e = {"linear": False, "is_3d": False, "corr": 0.0, "err": 0.0}
#     if not ms["sufficient"]: return e
#     hist = list(sess["phys_h"])
#     fws  = [h["face_width"] for h in hist]
#     nws  = [np.linalg.norm(np.array([h["all_landmarks"][49].x, h["all_landmarks"][49].y]) -
#                            np.array([h["all_landmarks"][279].x,h["all_landmarks"][279].y]))
#             for h in hist]
#     if len(fws) < max(5, Config.REQUIRED_FRAMES-1): return e
#     fw = np.array(fws); nw = np.array(nws)
#     sl, ic = np.polyfit(fw, nw, 1)
#     err    = float(np.std(nw - (sl*fw+ic)))
#     corr   = float(np.corrcoef(fw,nw)[0,1])
#     return {"linear": corr>Config.LINEARITY_CORR and err<Config.LINEARITY_ERR_MAX,
#             "is_3d": err>0.0006, "corr": corr, "err": err}

# def _rigid(sess, p):
#     sess.setdefault("rig_h", deque(maxlen=8))
#     lm = p["all_landmarks"]
#     le = np.array([lm[33].x,lm[33].y]); re = np.array([lm[263].x,lm[263].y])
#     ns = np.array([lm[1].x,lm[1].y]);   mo = np.array([lm[13].x,lm[13].y])
#     ed = np.linalg.norm(le-re)
#     sess["rig_h"].append((np.linalg.norm(ns-le)/(ed+1e-6),
#                           np.linalg.norm(mo-ns)/(ed+1e-6)))
#     if len(sess["rig_h"]) < 6: return False
#     return np.var(np.array(sess["rig_h"]),axis=0).mean() < 0.00002

# def _affine(sess, p):
#     lm  = p["all_landmarks"]
#     idx = [33,263,1,61,291,199,234,454]
#     cur = np.array([[lm[i].x,lm[i].y] for i in idx], dtype=np.float32)
#     if "aff_pr" not in sess:
#         sess["aff_pr"] = cur; sess.setdefault("aff_h", deque(maxlen=8)); return False
#     pr = sess["aff_pr"]; sess["aff_pr"] = cur
#     M, _ = cv2.estimateAffinePartial2D(pr, cur, method=cv2.LMEDS)
#     if M is None: sess["aff_h"].append(False); return False
#     pred = cv2.transform(pr[None,:,:], M)[0]
#     ok   = (float(np.mean(np.linalg.norm(cur-pr,axis=1)))>0.004 and
#             float(np.mean(np.linalg.norm(pred-cur,axis=1)))<0.0015)
#     sess["aff_h"].append(ok)
#     return float(np.mean(sess["aff_h"])) >= 0.70 if len(sess["aff_h"])>=5 else False

# def _planar(sess, p):
#     sess.setdefault("pln_h", deque(maxlen=6))
#     lm = p["all_landmarks"]
#     ns = np.array([lm[1].x,lm[1].y]); le = np.array([lm[234].x,lm[234].y]); re = np.array([lm[454].x,lm[454].y])
#     fw = np.linalg.norm(le-re)
#     sess["pln_h"].append(np.linalg.norm(ns-(le+re)/2)/(fw+1e-6))
#     return np.std(np.array(sess["pln_h"]))<0.0015 if len(sess["pln_h"])>=5 else False

# def _translation(sess, p):
#     sess.setdefault("trn_h", deque(maxlen=6))
#     lm = p["all_landmarks"]
#     ns = np.array([lm[1].x,lm[1].y])
#     sess["trn_h"].append([np.linalg.norm(np.array([lm[33].x,lm[33].y])-ns),
#                           np.linalg.norm(np.array([lm[263].x,lm[263].y])-ns),
#                           np.linalg.norm(np.array([lm[152].x,lm[152].y])-ns)])
#     if len(sess["trn_h"]) < 5: return False
#     h = np.array(sess["trn_h"]); n = h/(h.mean(axis=1,keepdims=True)+1e-6)
#     return np.var(n) < 0.0005

# def _zoom_photo(sess, p, meta):
#     """
#     FIX #2, #6: Adjusted zoom detection thresholds to prevent false positives
#     from normal user movements like leaning back or slight head tilts.
#     New thresholds:
#     - ZOOM_SC_CHANGE: 0.25 (was 0.18) - require 25% face size change
#     - ZOOM_SC_CONSIST: 0.78 (was 0.72) - require 78% monotonic direction
#     - ZOOM_YAW_SPAN: 0.020 (was 0.035) - stricter yaw span
#     - ZOOM_EYE_SPAN: 0.012 (was 0.016) - stricter eye ratio change
#     - ZOOM_FISH_SPAN: 0.005 (was 0.007) - stricter fisheye change
#     """
#     sess.setdefault("zm_h", deque(maxlen=8))
#     sess["zm_h"].append({"fr": float(meta.get("face_ratio",0)),
#                          "y":  float(p.get("yaw_estimate",0)),
#                          "e":  float(p.get("eye_ratio",0)),
#                          "f":  float(p.get("fisheye_ratio",0))})
#     if len(sess["zm_h"]) < 6: return False
#     h = list(sess["zm_h"])
#     R = np.array([x["fr"] for x in h], dtype=np.float32)
#     Y = np.array([x["y"]  for x in h], dtype=np.float32)
#     E = np.array([x["e"]  for x in h], dtype=np.float32)
#     F = np.array([x["f"]  for x in h], dtype=np.float32)
#     rsc = abs(R[-1]-R[0])/max(R[0],1e-6)
#     d = np.diff(R); nz = d[np.abs(d)>1e-5]
#     if nz.size < 4: return False
#     sc = max(float(np.mean(nz>0)), float(np.mean(nz<0)))
#     return (rsc>Config.ZOOM_SC_CHANGE and sc>Config.ZOOM_SC_CONSIST and
#             float(np.max(Y)-np.min(Y))<Config.ZOOM_YAW_SPAN and
#             float(np.max(E)-np.min(E))<Config.ZOOM_EYE_SPAN and
#             float(np.max(F)-np.min(F))<Config.ZOOM_FISH_SPAN)

# def _tex_static(sess, face_crop):
#     gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
#     sess.setdefault("tex_h", deque(maxlen=6))
#     sess["tex_h"].append(float(np.mean(np.abs(cv2.Laplacian(gray,cv2.CV_64F)))))
#     return np.std(np.array(sess["tex_h"])) < 0.15 if len(sess["tex_h"])>=5 else False


# def detect_camera_profile(face):
#     gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)

#     brightness = np.mean(gray)
#     sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()

#     if brightness < 60:
#         return "low_light"
#     elif brightness > 200:
#         return "overexposed"
#     elif sharpness < 50:
#         return "low_quality"
#     elif sharpness > 300:
#         return "over_sharp"
#     else:
#         return "normal"
    

# # ══════════════════════════════════════════════════════════════════════════════
# # MiniFASNet 
# # ══════════════════════════════════════════════════════════════════════════════
# def check_spoof_onnx(original_frame, bbox):
#     """
#     FIX #7: Added proper coordinate validation and fallback handling.
#     If original_frame has different dimensions than expected, validate bbox
#     coordinates are correct. If bbox is out of bounds for the frame, return
#     live probability 1.0 (conservative) and log the error.
#     """
#     if spoof_session is None or original_frame is None or original_frame.size == 0:
#         return 1.0
    
#     try:
#         x, y, bw, bh = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
#         H, W = original_frame.shape[:2]
        
#         # FIX #7: Validate bbox is in original frame coordinate space
#         if not (0 <= x < W and 0 <= y < H):
#             logger.warning(
#                 f"Spoof check bbox out of bounds: bbox=({x},{y},{bw},{bh}) "
#                 f"but frame is {W}x{H}. Returning conservative live_prob=1.0"
#             )
#             return 1.0
        
#         cx = x + bw//2; cy = y + bh//2
#         nw = int(bw * 2.2); nh = int(bh * 2.2)
#         x1 = cx - nw//2; y1 = cy - nh//2; x2 = x1 + nw; y2 = y1 + nh
        
#         # Validate cropping boundaries
#         if not (0 <= x1 < W and 0 <= y1 < H and x2 > 0 and y2 > 0):
#             logger.warning(f"Spoof check crop out of bounds, returning live_prob=1.0")
#             return 1.0
        
#         # Apply safe padding
#         pl = max(0, -x1)
#         pt = max(0, -y1)
#         pr2 = max(0, x2 - W)
#         pb = max(0, y2 - H)
        
#         crop = original_frame[max(0,y1):min(H,y2), max(0,x1):min(W,x2)]
#         if crop.size == 0:
#             logger.debug(f"Spoof check crop empty, returning live_prob=1.0")
#             return 1.0
        
#         if pl or pt or pr2 or pb:
#             crop = cv2.copyMakeBorder(crop, pt, pb, pl, pr2, cv2.BORDER_REPLICATE)
        
#         img = cv2.resize(crop, (80, 80), interpolation=cv2.INTER_LINEAR)
#         img = img.astype(np.float32)
#         img = np.ascontiguousarray(img.transpose(2, 0, 1))[np.newaxis]
        
#         out = spoof_session.run(None, {_SPOOF_INPUT_NAME: img})[0][0]
#         e = np.exp(out - out.max())
#         p = e / e.sum()
        
#         live_prob = float(p[1]) if len(p) > 1 else 1.0
#         return live_prob
        
#     except Exception as err:
#         logger.warning(f"Spoof ONNX error: {err}, returning conservative 1.0")
#         return 1.0

# # ══════════════════════════════════════════════════════════════════════════════
# # ArcFace eye alignment
# # ══════════════════════════════════════════════════════════════════════════════
# def align_face_for_arcface(original_frame, left_eye, right_eye, output_size=112):
#     """
#     FIX #8: Removed unused parameter. This function aligns a face for ArcFace
#     based on eye positions in the original frame coordinate system.
#     """
#     try:
#         lx, ly = float(left_eye[0]), float(left_eye[1])
#         rx, ry = float(right_eye[0]), float(right_eye[1])
        
#         dx = rx - lx
#         dy = ry - ly
#         angle = float(np.degrees(np.arctan2(dy, dx)))
        
#         ecx = (lx + rx) * 0.5
#         ecy = (ly + ry) * 0.5
#         H, W = original_frame.shape[:2]
        
#         M = cv2.getRotationMatrix2D((ecx, ecy), angle, 1.0)
        
#         rot = cv2.warpAffine(original_frame, M, (W, H),
#                              flags=cv2.INTER_LINEAR,
#                              borderMode=cv2.BORDER_REPLICATE)
        
#         ed = float(np.hypot(dx, dy))
#         cs = max(int(ed * 3.4), output_size)
#         cx = int(ecx)
#         cy = int(ecy + ed * 0.30)
#         half = cs // 2
#         x1 = cx - half
#         y1 = cy - half
#         x2 = cx + half
#         y2 = cy + half
        
#         pl = max(0, -x1)
#         pt = max(0, -y1)
#         pr2 = max(0, x2 - W)
#         pb = max(0, y2 - H)
#         crop = rot[max(0, y1):min(H, y2), max(0, x1):min(W, x2)]
        
#         if crop.size == 0:
#             return None
        
#         if pl or pt or pr2 or pb:
#             crop = cv2.copyMakeBorder(crop, pt, pb, pl, pr2, cv2.BORDER_REPLICATE)
        
#         return cv2.resize(crop, (output_size, output_size), interpolation=cv2.INTER_LINEAR)
#     except Exception as e:
#         logger.error(f"Alignment crashed: {e}")
#         return None

# # ══════════════════════════════════════════════════════════════════════════════
# # Liveness scorer
# # ══════════════════════════════════════════════════════════════════════════════
# class LivenessScorer:
#     W = {
#         "bio":       35, "con_micro": 30, "depth":     25,
#         "rotation":  20, "parallax":  15, "any_3d":    15,
#         "blink":     10, "strong_yaw":10, "strong_3d": 25,
#         "any_micro": 15, "ai_bonus":  40, 
#         "no_photo":  15, "no_screen":  5, "no_replay":  5,
#         "photo":   -150, "screen":   -30, "replay":   -30,
#         "linear":   -60, "no_depth": -20, "static":   -25,
#         "rigid":   -120, "planar":  -140, "tex_st":  -130,
#         "trans":   -160,
#     }

#     def score(self, sig):
#         total = sum(self.W[k] for k,v in sig.items() if v and k in self.W)
#         total = max(0, min(100, total))
#         live_ev = any([sig.get("bio"), sig.get("con_micro"), sig.get("depth"),
#                        sig.get("rotation"), sig.get("strong_3d"), sig.get("any_micro"), sig.get("ai_bonus")])
#         photo = sig.get("photo", False)
        
#         is_static = (sig.get("static") and not sig.get("con_micro")
#                      and not sig.get("any_micro") and not sig.get("bio"))
                     
#         if photo:
#             dec = "REJECT"; total = 0
#         elif is_static and not live_ev:
#             dec = "REJECT"; total = min(total, 20)
#         elif not live_ev and total < 20:
#             dec = "REJECT"
#         elif total >= Config.ACCEPT_SCORE and live_ev:
#             dec = "ACCEPT"
#         elif total >= Config.REVIEW_SCORE:
#             dec = "REVIEW"
#         else:
#             dec = "REJECT"
#         return {"score": total, "decision": dec, "live_ev": live_ev}

# def _compute_spoof_risk(sess):
#     """
#     Returns 0-3. Catches AI doubt, heuristics, and perfectly flat surfaces.
    
#     FIX #7: Improved AI history averaging. Now requires minimum samples
#     before trusting the AI average, preventing single-frame glitches.
#     """
#     risk = 0

#     ai_hist = list(sess.get("ai_h", []))
    
#     # FIX #7: Require minimum AI history before using it for risk assessment
#     if len(ai_hist) >= 2:
#         avg_ai = float(np.mean(ai_hist[-4:]))
#     else:
#         avg_ai = 1.0  # Conservative default if insufficient history

#     # Strict AI gate to protect against false spoof accusations
#     if avg_ai < 0.20:
#         risk += 3
#     elif avg_ai < 0.50:
#         risk += 2
#     elif avg_ai < 0.70:
#         risk += 1

#     pr = sess.get("last_pr", {})
#     sr = sess.get("last_sr", {})
#     rr = sess.get("last_rr", {})

#     if pr.get("is_photo"):
#         risk += 3
#     if sr.get("is_screen"):
#         risk += 2
#     if rr.get("is_replay"):
#         risk += 2

#     # --- THE PRINTED IMAGE DETECTOR ---
#     surf_votes = sess.get("_spoof_surf_votes", 0)
#     has_parallax = sess.get("last_parallax", True)
    
#     if surf_votes >= 2 and not has_parallax:
#         risk += 3  # It's a flat object!
#     # ----------------------------------

#     return min(risk, 3)

# # ══════════════════════════════════════════════════════════════════════════════
# # MAIN LIVENESS PIPELINE
# # ══════════════════════════════════════════════════════════════════════════════
# def check_liveness_production(face_crop, bbox_metadata, sess, original_frame=None):
#     """
#     Main liveness check pipeline. Returns (is_live, status_message).
    
#     Fixes applied:
#     - FIX #2: Zoom thresholds increased to prevent false positives
#     - FIX #3: ai_h properly initialized in reset_session_data()
#     - FIX #6: Proper bbox coordinate validation
#     - FIX #7: Minimum AI samples before early accept
#     """
#     if sess.get("liveness_start") is None:
#         sess["liveness_start"] = time.time()
#         sess["frame_cnt"]  = 0
#         sess["proc_cnt"]   = 0
#         return False, "Initializing..."

#     sess["frame_cnt"] = sess.get("frame_cnt",0) + 1
#     elapsed = time.time() - sess["liveness_start"]
#     runtime = get_runtime_profile(sess)

#     # OLD:
#     # if elapsed > Config.GLOBAL_TIMEOUT:
#     if elapsed > float(runtime["global_timeout"]):
#         return False, "Timeout - Try Again"

#     effective_frame_skip = max(1, int(runtime["frame_skip"]))

#     # OLD:
#     # if Config.FRAME_SKIP > 1 and sess["frame_cnt"] % Config.FRAME_SKIP != 0:
#     if effective_frame_skip > 1 and sess["frame_cnt"] % effective_frame_skip != 0:
#         return sess.get("last_r", (False, "Processing..."))

#     sess["proc_cnt"] = sess.get("proc_cnt",0) + 1

#     lighting = analyze_lighting(face_crop, sess)
#     ls       = sess.get("lighting_state", {})
#     br       = float(ls.get("brightness", 255))

#     # --- STRICT LIGHTING GATES ---
#     if br < 35.0 or lighting == "very_dark":
#         r = (False, "🌙 Too dark — please step into better light")
#         sess["last_r"] = r
#         return r
        
#     if br > 230.0 or lighting in ("overexposed", "very_bright"):
#         r = (False, "☀️ Too bright — please avoid harsh light")
#         sess["last_r"] = r
#         return r
#     # ----------------------------------

#     enhanced = enhance_for_lighting(face_crop, lighting)
#     q_ok, q_msg = check_face_quality(enhanced, lighting, sess)
#     if not q_ok:
#         sess["bad_q"] = sess.get("bad_q",0)+1
#         if sess["bad_q"] > 25:
#             r=(False,q_msg)
#             sess["last_r"]=r
#             return r
#     else:
#         sess["bad_q"] = 0

#     physics = extract_landmarks_and_physics(enhanced, bbox_metadata["size"])

#     if physics is None:
#         sess["noface_s"] = sess.get("noface_s",0)+1
#         stk = sess["noface_s"]
#         if stk >= Config.NO_FACE_FRAMES:
#             r=(False,"❌ No valid face detected")
#             sess["last_r"]=r
#             return r
#         if stk >= 4:
#             for k in ["phys_h","tot_d","mot_det","micro_h","micro_d","bio_h",
#                       "pln_h","trn_h","rig_h","aff_pr","aff_h","zm_h","rep_sigs",
#                       "mot_h","loop_hits","ham_h","prev_sig","photo_s","screen_s",
#                       "replay_s","dist_ps","phone_ps","zoom_ps","pm_s","llp_s",
#                       "llr_s","llv_s","spoof_av","prev_edges","prev_scr_br",
#                       "prev_rep","flicker","photo_dets"]:
#                 sess.pop(k, None)
#         r=(False,"Align face with camera" if stk>8 else "Face lost")
#         sess["last_r"]=r
#         return r
#     else:
#         sess["noface_s"] = 0
#         sess["last_physics"] = physics

#     blink_r = detect_blinks(sess, physics["ear_left"], physics["ear_right"])
#     micro_r = detect_micro_movements(sess, physics)
#     bio_mot = detect_biological_motion(sess, physics)

#     rigid_a = _rigid(sess, physics)
#     aff_a   = _affine(sess, physics)
#     plan_a  = _planar(sess, physics)
#     tex_a   = _tex_static(sess, enhanced)
#     tran_a  = _translation(sess, physics)
#     zoom_a  = _zoom_photo(sess, physics, bbox_metadata)

#     is_dist = bbox_metadata["face_ratio"] < Config.DIST_USER_THR

#     # OLD:
#     # run_heavy = (sess["proc_cnt"] % Config.SPOOF_EVERY_N == 0)
#     run_heavy = (sess["proc_cnt"] % max(1, int(runtime["spoof_every_n"])) == 0)
#     if run_heavy:
#         # FIX #6: Ensure original_frame is properly passed
#         _fr = original_frame if original_frame is not None else face_crop
#         _bbox = bbox_metadata.get("bbox",(0,0,face_crop.shape[1],face_crop.shape[0]))
        
#         # Only use bbox if we have the original frame; otherwise skip AI check conservatively
#         if original_frame is not None:
#             ai_live = check_spoof_onnx(_fr, _bbox)
#         else:
#             ai_live = 1.0  # Conservative: assume live if no original frame
        
#         sess.setdefault("ai_h", deque(maxlen=Config.AI_HIST_LEN)).append(ai_live)
#         sess["last_ai"] = ai_live

#         pr  = _detect_photo(face_crop, sess)
#         pre = _detect_photo(enhanced, sess)
#         pr  = pr  if pr.get("score",0)  >= pre.get("score",0)  else pre
#         pr["is_photo"]         = bool(pr.get("is_photo")  or pre.get("is_photo"))
#         pr["indicator_count"]  = max(pr.get("indicator_count",0), pre.get("indicator_count",0))
#         pr["confidence"]       = max(pr.get("confidence",0.0),    pre.get("confidence",0.0))

#         rr  = _detect_replay(face_crop, sess)
#         rre = _detect_replay(enhanced, sess)
#         rr  = rr  if rr.get("score",0)  >= rre.get("score",0)  else rre
#         rr["is_replay"] = bool(rr.get("is_replay") or rre.get("is_replay"))
#         rr["score"]     = max(rr.get("score",0), rre.get("score",0))

#         sr  = _detect_screen(face_crop, sess)
#         sre = _detect_screen(enhanced, sess)
#         sr  = sr  if sr.get("score",0)  >= sre.get("score",0)  else sre
#         sr["is_screen"] = bool(sr.get("is_screen") or sre.get("is_screen"))
#         sr["score"]     = max(sr.get("score",0), sre.get("score",0))

#         sess["last_pr"] = pr
#         sess["last_sr"] = sr
#         sess["last_rr"] = rr
#     else:
#         ai_live = sess.get("last_ai", 1.0)
#         pr  = sess.get("last_pr", {"is_photo":False,"indicator_count":0,"confidence":0,"score":0})
#         sr  = sess.get("last_sr", {"is_screen":False,"score":0})
#         rr  = sess.get("last_rr", {"is_replay":False,"score":0})

#     ms   = analyze_motion_state(sess, physics)
#     geom = detect_3d_geometry(sess, ms, is_dist)
#     linr = detect_linearity(sess, ms)

#     sess["last_linear"] = linr["linear"]
#     sess["last_parallax"] = geom["par"] > Config.PARALLAX_THR
    
#     surf_votes = sum([plan_a, rigid_a, aff_a, tran_a, tex_a, zoom_a])
#     sess["_spoof_surf_votes"] = surf_votes
    
#     if not ms["sufficient"]:
#         r = (False, "Analyzing Face...")
#         sess["last_r"]=r
#         return r

#     dark_mode    = lighting in ("very_dark","dark","backlit")
#     lc_thr       = 0.10 if dark_mode else 0.12
#     has_depth    = any([geom["par"]>Config.PARALLAX_THR, geom["yaw"]>Config.YAW_THR,
#                         geom["fish"]>Config.FISHEYE_THR, geom["zoom"], geom["strong"]])

#     # ── IMMEDIATE HARD REJECTS ──────────────────────────────────────────────
#     ai_hist = list(sess.get("ai_h", []))
#     # FIX #7: Only use AI average if we have sufficient history
#     if len(ai_hist) >= 2:
#         avg_ai = float(np.mean(ai_hist[-2:]))
#     else:
#         avg_ai = 1.0

#     # if len(ai_hist) >= 2 and avg_ai < 0.20:
#     #     r = (False, f"❌ Spoof Detected by AI ({avg_ai:.2f})")
#     #     sess["last_r"] = r
#     #     return r

#     # if sr["is_screen"] or sr.get("score", 0) > 45:
#     #     r = (False, "❌ Spoof Screen Detected")
#     #     sess["last_r"] = r
#     #     return r
        
#     # if rr["is_replay"] or rr.get("score", 0) > 45:
#     #     r = (False, "❌ Spoof Video Replay Detected")
#     #     sess["last_r"] = r
#     #     return r

#     is_mobile = sess.get("device") == "mobile"

#     ai_thr = 0.15 if is_mobile else 0.20

#     if len(ai_hist) >= 2 and avg_ai < ai_thr:
#         return False, f"❌ Spoof Detected by AI ({avg_ai:.2f})"


#     if sr["is_screen"] or sr.get("score", 0) > (55 if is_mobile else 45):
#         return (False, "❌ Spoof Screen Detected")
       

#     if rr["is_replay"] or rr.get("score", 0) > (60 if is_mobile else 45):
#         return (False, "❌ Spoof Video Replay Detected")


#     if (linr["linear"] or surf_votes >= 2) and not sess["last_parallax"] and avg_ai < 0.85:
#         r = (False, "❌ Spoof Printed Media (2D Plane)")
#         sess["last_r"] = r
#         return r
#     # ────────────────────────────────────────────────────────────────────────

#     has_live = (
#         blink_r["count"] >= 1         or
#         micro_r["consistency"] >= lc_thr or
#         micro_r["raw_dets"] >= 1      or
#         bio_mot
#     )

#     if surf_votes >= 2 or linr["linear"] or sr["is_screen"] or rr["is_replay"] or avg_ai < 0.60:
#         has_live = False
#         bio_mot = False
#         blink_seen = False
#         micro_r["consistency"] = 0.0
#         micro_r["raw_dets"] = 0

#     low_light = bool(ls.get("is_backlit") or lighting in ("very_dark","dark"))
#     raw_photo = bool(pr.get("is_photo",False))
#     sess["raw_ps"] = (sess.get("raw_ps",0)+1) if raw_photo else 0

#     if low_light:
#         sp_photo = (pr.get("score",0)>=78 and pr.get("indicator_count",0)>=3
#                     and pr.get("confidence",0)>=0.50 and not has_live
#                     and (sr.get("is_screen") or rr.get("is_replay") or surf_votes>=3))
#     else:
#         sp_photo = (pr.get("score",0)>=92 and pr.get("indicator_count",0)>=4
#                     and pr.get("confidence",0)>=0.62)

#     corroborated = (sr.get("is_screen") or rr.get("is_replay") or surf_votes >= (2 if low_light else 3))
#     confirmed_photo = sp_photo or (sess.get("raw_ps",0)>=2 and corroborated and not has_live)


#     is_mobile = sess.get("device") == "mobile"

#     if confirmed_photo and not has_live:
#         sess["photo_warning"] = True



#     # if confirmed_photo and not has_live:
#     #     r = (False, "❌ Spoof Printed Photo Detected")
#     #     sess["last_r"] = r
#     #     return r

#     if confirmed_photo and not has_live:
#         return False, "❌ Spoof Printed Photo Detected"
#     # if is_mobile and pr.get("score", 0) < 110:
#         # pass # allow (false positive case)

#     # else:
#         # return False, "❌ Spoof Printed Photo Detected"



#     mc_con     = micro_r["consistency"]
#     has_con_mc = mc_con >= Config.MICRO_CONSISTENCY
#     has_any_mc = micro_r["raw_dets"]>0 or mc_con>0.12
#     blink_seen = blink_r["count"] >= 1

#     ai_highly_confident = sess.get("last_ai", 1.0) > 0.88
    
#     if surf_votes >= 1 or linr["linear"]:
#         ai_highly_confident = False

#     live_anchor = (
#         blink_seen          or
#         bio_mot             or
#         has_con_mc          or
#         has_depth           or
#         ai_highly_confident
#     )

#     if sess.get("device") == "mobile":
#         if has_con_mc or bio_mot:
#             live_anchor = True

#     live_cues = sum([1 if blink_seen else 0, 
#                      1 if has_depth else 0, 
#                      1 if has_con_mc else 0, 
#                      1 if bio_mot else 0,
#                      1 if ai_highly_confident else 0])

#     def _feat():
#         f = []
#         if linr["is_3d"]:              f.append("3D")
#         if ai_highly_confident:        f.append("Live")
#         elif has_con_mc or has_any_mc: f.append(f"Live({int(mc_con*100)}%)")
#         if has_depth:                  f.append("Depth")
#         if bio_mot:                    f.append("Bio")
#         return "+".join(f) if f else "Verified"

#     sig = {
#         "bio":        bio_mot,
#         "con_micro":  has_con_mc,
#         "depth":      has_depth,
#         "rotation":   geom["rot"],
#         "parallax":   geom["par"] > Config.PARALLAX_THR,
#         "any_3d":     has_depth or geom["par"]>Config.PARALLAX_THR,
#         "blink":      blink_seen,
#         "strong_yaw": geom["yaw"] > 0.10,
#         "strong_3d":  geom["strong"],
#         "any_micro":  has_any_mc,
#         "ai_bonus":   ai_highly_confident,
#         "no_photo":   not confirmed_photo,
#         "no_screen":  not sr["is_screen"],
#         "no_replay":  not rr["is_replay"],
#         # "photo":      confirmed_photo,
#         "photo":      confirmed_photo and not sess.get("photo_warning", False),
#         "screen":     sr["is_screen"],
#         "replay":     rr["is_replay"],
#         "linear":     linr["linear"],
#         "no_depth":   not has_depth,
#         "static":     not (ms["has_motion"] or micro_r["consistency"]>0.12 or bio_mot),
#         "rigid":      rigid_a,
#         "planar":     plan_a,
#         "tex_st":     tex_a,
#         "trans":      tran_a,
#     }
#     scorer = LivenessScorer()
#     res    = scorer.score(sig)

#     # ── OCCLUSION & JUNK EMBEDDING PREVENTION ───────────────────────────────
#     eyes_closed = physics["ear_left"] < 0.14 and physics["ear_right"] < 0.14
#     face_occluded = physics["asymmetry"] > 0.38
    
#     if eyes_closed:
#         r = (False, "👀 Please open your eyes clearly")
#         sess["last_r"] = r
#         return r
        
#     if face_occluded:
#         r = (False, "✋ Face occluded - Please look straight")
#         sess["last_r"] = r
#         return r
#     # ────────────────────────────────────────────────────────────────────────

#     # ── EARLY ACCEPT ─────────────────────────────────────────────────────────
#     # FIX #7: Require minimum AI history samples before early accept
#     if (elapsed >= 1.0 and res["score"] >= Config.EARLY_ACCEPT_SCORE and
#         len(ai_hist) >= Config.AI_MIN_SAMPLES_EARLY_ACCEPT):
#         if live_anchor:
#             if live_cues < Config.MIN_LIVE_CUES:
#                 r=(False,"Almost there...")
#                 sess["last_r"]=r
#                 return r
            
#             _risk = _compute_spoof_risk(sess)
#             sess["spoof_risk_level"] = _risk
#             _strong_live = (sess.get("last_ai", 1.0) >= 0.85)
            
#             if _risk >= 3 and not _strong_live:
#                 sess["force_new_id"] = True
#             else:
#                 sess["force_new_id"] = False
                
#             r=(True, f"✅ {_feat()} [{res['score']}]")
#             sess["last_r"]=r
#             return r

#     # ── ACCEPT ───────────────────────────────────────────────────────────────
#     if res["decision"] == "ACCEPT":
#         if elapsed < Config.MIN_VERIFY_TIME:
#             r=(False,"Scanning...")
#             sess["last_r"]=r
#             return r
#         if not live_anchor:
#             r=(False,"Processing...")
#             sess["last_r"]=r
#             return r
#         if live_cues < Config.MIN_LIVE_CUES:
#             r=(False,"Almost there...")
#             sess["last_r"]=r
#             return r
            
#         _risk = _compute_spoof_risk(sess)
#         sess["spoof_risk_level"] = _risk
#         _strong_live = (sess.get("last_ai", 1.0) >= 0.85)
        
#         if _risk >= 3 and not _strong_live:
#             sess["force_new_id"] = True
#         else:
#             sess["force_new_id"] = False
            
#         r=(True, f"✅ {_feat()} [{res['score']}]")
#         sess["last_r"]=r
#         return r
    
#     # ── REJECT ────────────────────────────────────────────────────────────────
#     if res["decision"] == "REJECT":
#         if not res["live_ev"] and linr["linear"]:
#             return (False,"❌ 2D image detected")
#         if elapsed > Config.MAX_VERIFY_TIME:
#             return (False,"Verification timeout")
#         r=(False,f"Analyzing... [{res['score']}]")
#         sess["last_r"]=r
#         return r

#     # ── REVIEW ────────────────────────────────────────────────────────────────
#     parts = []
#     if linr["is_3d"]:    parts.append("3D✅")
#     if ai_highly_confident: parts.append("Live✅")
#     if has_depth:         parts.append("Depth✅")
#     if parts:
#         r=(False, f"{' '.join(parts)} [{res['score']}]")
#     else:
#         r=(False, "Analyzing Face...")
#     sess["last_r"]=r
#     return r

# def get_performance_stats(sess):
#     if "liveness_start" not in sess: return {}
#     el = time.time() - sess["liveness_start"]
#     fc = sess.get("frame_cnt",0); pc = sess.get("proc_cnt",0)
#     return {"hardware_mode": HARDWARE_MODE, "elapsed_time": el,
#             "total_frames": fc, "processed_frames": pc,
#             "fps": fc/el if el>0 else 0,
#             "processing_fps": pc/el if el>0 else 0,
#             "skip_ratio": 1-(pc/max(fc,1)),
#             "frame_skip": Config.FRAME_SKIP,
#             "worker_threads": WORKER_THREADS}














# Thisis the another version we did manything s but those things are not gone be worked so we stop this versin for now 


# import cv2
# import numpy as np
# import time
# import mediapipe as mp
# import threading
# from collections import deque
# from concurrent.futures import ThreadPoolExecutor
# import multiprocessing
# import os
# import logging

# logger = logging.getLogger(__name__)

# import onnxruntime as ort

# # ══════════════════════════════════════════════════════════════════════════════
# # MiniFASNet  load
# # ══════════════════════════════════════════════════════════════════════════════
# _SPOOF_MODEL_PATH = "./models/MiniFASNetV2.onnx"

# try:
#     if os.path.exists(_SPOOF_MODEL_PATH):
#         _so = ort.SessionOptions()
#         _so.intra_op_num_threads   = 2
#         _so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
#         spoof_session     = ort.InferenceSession(
#             _SPOOF_MODEL_PATH, sess_options=_so,
#             providers=["CPUExecutionProvider"])
#         _SPOOF_INPUT_NAME = spoof_session.get_inputs()[0].name
#         logger.info("✅ MiniFASNet loaded")
#     else:
#         logger.warning("⚠️  MiniFASNet not found — AI vote disabled")
#         spoof_session     = None
#         _SPOOF_INPUT_NAME = None
# except Exception as _e:
#     logger.error(f"MiniFASNet load error: {_e}")
#     spoof_session     = None
#     _SPOOF_INPUT_NAME = None

# # ══════════════════════════════════════════════════════════════════════════════
# # Hardware
# # ══════════════════════════════════════════════════════════════════════════════
# def _hw():
#     n = multiprocessing.cpu_count()
#     try:
#         import torch
#         if torch.cuda.is_available() and n >= 4:
#             return "high_performance"
#     except Exception:
#         pass
#     return "desktop" if n >= 4 else "embedded"

# HARDWARE_MODE  = _hw()
# WORKER_THREADS = {"high_performance": 3, "desktop": 2, "embedded": 1}[HARDWARE_MODE]
# executor       = ThreadPoolExecutor(max_workers=WORKER_THREADS)

# # ══════════════════════════════════════════════════════════════════════════════
# # MediaPipe
# # ══════════════════════════════════════════════════════════════════════════════
# _mp_lock    = threading.Lock()
# face_detector = mp.solutions.face_detection.FaceDetection(
#     model_selection=0, min_detection_confidence=0.45)
# face_mesh     = mp.solutions.face_mesh.FaceMesh(
#     static_image_mode=False, max_num_faces=1,
#     refine_landmarks=False,
#     min_detection_confidence=0.45, min_tracking_confidence=0.45)

# # ══════════════════════════════════════════════════════════════════════════════
# # Config
# # ══════════════════════════════════════════════════════════════════════════════
# class Config:
#     MIN_FACE_SIZE       = 70
#     # MIN_FACE_SIZE       = 50
#     MIN_BRIGHTNESS      = 8

#     GLOBAL_TIMEOUT      = 15.0
#     MAX_VERIFY_TIME     = 10.0
#     MIN_VERIFY_TIME     = 0.5          
#     REQUIRED_FRAMES     = 6  # Kept at 6 to ensure 2D math arrays fill properly

#     MIN_MOTION_THR      = 0.0007       
#     MICRO_FRAMES_MIN    = 4
#     MICRO_CONSISTENCY   = 0.18         
#     MICRO_VAR_LO        = 0.00004
#     MICRO_VAR_HI        = 0.028

#     PARALLAX_THR        = 0.0018
#     YAW_THR             = 0.028
#     FISHEYE_THR         = 0.0010
#     ASYM_THR            = 0.006
#     STRONG_3D_THR       = 0.006

#     LINEARITY_CORR      = 0.997
#     LINEARITY_ERR_MAX   = 0.0002

#     PHOTO_SCORE_THR     = 58
#     SCREEN_SCORE_THR    = 55   
#     REPLAY_SCORE_THR    = 55   
    
#     PHOTO_MIN_IND       = 3
#     GLOSSY_CNT_THR      = 2
#     PRINTER_FREQ_THR    = 0.17
#     MOIRE_THR           = 0.15

#     ACCEPT_SCORE        = 55           
#     REVIEW_SCORE        = 35
#     EARLY_ACCEPT_SCORE  = 80           

#     AI_MIN_ELAPSED      = 4.0
#     AI_HIST_LEN         = 12
#     AI_AVG_THRESHOLD    = 0.05         
#     AI_MIN_HEURISTICS   = 2
    
#     # FIX #2, #6: Increased zoom thresholds to prevent false positives
#     # from normal user movements like leaning back or slight head tilts
#     ZOOM_SC_CHANGE      = 0.25  # was 0.18: increased from 18% to 25%
#     ZOOM_SC_CONSIST     = 0.78  # was 0.72: increased from 72% to 78%
#     ZOOM_YAW_SPAN       = 0.020  # was 0.035: decreased from 3.5° to 2.0° (stricter)
#     ZOOM_EYE_SPAN       = 0.012  # was 0.016: decreased from 1.6% to 1.2%
#     ZOOM_FISH_SPAN      = 0.005  # was 0.007: decreased from 0.7% to 0.5%

#     EXTREME_DARK_FRAMES = 3
#     NO_FACE_FRAMES      = 45

#     MIN_LIVE_CUES       = 1            

#     DIST_USER_THR           = 0.15
#     DIST_PHOTO_BAND_MIN     = 0.05
#     DIST_PHOTO_BAND_MAX     = 0.18
#     DIST_PHOTO_VOTES        = 2
#     DIST_PHONE_BAND_MIN     = 0.015
#     DIST_PHONE_BAND_MAX     = 0.060
#     DIST_PHONE_VOTES        = 2

#     SIDE_DIFF_THR       = 52.0
#     BACKLIGHT_THR       = 24.0
#     MIN_LOCAL_CONTR     = 16.0
#     MIN_DYN_RANGE       = 24.0
#     OVEREXP_BRIGHT      = 228
#     OVEREXP_CONTR_MAX   = 28

#     # FRAME_SKIP          = 1
#     FRAME_SKIP          = 2

#     ENABLE_CACHE        = True
#     # SPOOF_EVERY_N       = 2
#     SPOOF_EVERY_N       = 3
    
#     # FIX #7: Minimum AI history for reliable averaging (prevent single-frame glitches)
#     AI_MIN_SAMPLES_EARLY_ACCEPT = 3  # Require at least 3 AI samples before early accept


# def get_runtime_profile(sess):
#     """
#     Runtime tuning layer for different camera/network conditions.
#     This does not replace the core liveness/spoof/lighting logic; it only
#     adapts timing and frame-budget requirements for slower mobile/tablet flows.
#     """
#     device = str((sess or {}).get("portable_client", (sess or {}).get("device", "desktop"))).lower()
#     is_portable = device in ("mobile", "tablet")

#     return {
#         "global_timeout": 26.0 if is_portable else Config.GLOBAL_TIMEOUT,
#         "frame_skip": 1 if is_portable else Config.FRAME_SKIP,
#         "required_frames": 4 if is_portable else Config.REQUIRED_FRAMES,
#         "spoof_every_n": 2 if is_portable else Config.SPOOF_EVERY_N,
#     }

# # ══════════════════════════════════════════════════════════════════════════════
# # Face detection
# # ══════════════════════════════════════════════════════════════════════════════
# def detect_face(frame, sess=None):
#     if frame is None or frame.size == 0:
#         return None, None
#     if sess and Config.ENABLE_CACHE and "last_bbox" in sess:
#         if sess.get("frames_since_det", 99) < 3:
#             sess["frames_since_det"] += 1
#             x, y, bw, bh = sess["last_bbox"]
#             H, W, _ = frame.shape
#             if 0 <= x < W and 0 <= y < H and x+bw <= W and y+bh <= H:
#                 fc = frame[y:y+bh, x:x+bw]
#                 try:
#                     fc = cv2.resize(fc, (256, 256))
#                     return fc, {"bbox": (x,y,bw,bh),
#                                 "center": (x+bw//2, y+bh//2),
#                                 "size": max(bw,bh),
#                                 "face_ratio": (bw*bh)/(H*W)}
#                 except Exception:
#                     pass

#     rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
#     with _mp_lock:
#         res = face_detector.process(rgb)
#     if not res.detections:
#         if sess: sess["frames_since_det"] = 0
#         return None, None

#     bb = res.detections[0].location_data.relative_bounding_box
#     H, W, _ = frame.shape
#     x  = max(0, int(bb.xmin * W));    y  = max(0, int(bb.ymin * H))
#     bw = min(int(bb.width  * W), W-x); bh = min(int(bb.height * H), H-y)


    
#     # if bw < Config.MIN_FACE_SIZE or bh < Config.MIN_FACE_SIZE:
#     #     if sess: sess["frames_since_det"] = 0
#     #     return None, None

#     min_face = 70 

#     if sess and sess.get("device") == "mobile":
#         min_face = 45 if sess.get("far_face") else 60

#     if bw < min_face or bh < min_face:
#         if sess: sess["frames_since_det"] = 0
#         return None, None

#     if sess:
#         sess["last_bbox"]       = (x, y, bw, bh)
#         sess["frames_since_det"]= 0

#     fc = frame[y:y+bh, x:x+bw]
#     try:
#         fc = cv2.resize(fc, (256, 256))
#     except Exception:
#         return None, None
#     return fc, {"bbox": (x,y,bw,bh), "center": (x+bw//2,y+bh//2),
#                 "size": max(bw,bh), "face_ratio": (bw*bh)/(H*W)}

# # ══════════════════════════════════════════════════════════════════════════════
# # Lighting
# # ══════════════════════════════════════════════════════════════════════════════
# def analyze_lighting(face, sess=None):
#     gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
#     H, W = gray.shape
#     br   = float(np.mean(gray))
#     co   = float(np.std(gray))
#     dy   = float(np.percentile(gray, 90) - np.percentile(gray, 10))
#     sd   = abs(float(np.mean(gray[:, :max(1,W//2)])) - float(np.mean(gray[:, max(1,W//2):])))
#     b    = max(8, min(H,W)//10)
#     ctr  = gray[b:H-b, b:W-b] if (H-2*b)>8 and (W-2*b)>8 else gray
#     bm   = np.ones_like(gray, dtype=np.uint8)
#     if ctr.shape != gray.shape: bm[b:H-b, b:W-b] = 0
#     bv   = gray[bm==1]
#     bdelta = float(np.mean(bv) if bv.size else br) - float(np.mean(ctr))
#     sr   = sd >= Config.SIDE_DIFF_THR  and co >= 12 and dy >= 18
#     br2  = bdelta >= Config.BACKLIGHT_THR and br < 145 and co >= 10
#     ov   = br >= Config.OVEREXP_BRIGHT and co <= Config.OVEREXP_CONTR_MAX
#     if sess is not None:
#         sess["side_s"] = (sess.get("side_s",0)+1) if sr  else 0
#         sess["back_s"] = (sess.get("back_s",0)+1) if br2 else 0
#         is_side = sess["side_s"] >= 2
#         is_back = sess["back_s"] >= 2
#     else:
#         is_side = sr; is_back = br2
#     if   ov:       cond = "overexposed"
#     elif is_back:  cond = "backlit"
#     elif is_side:  cond = "side_lit"
#     elif br < 40:  cond = "very_dark"
#     elif br < 80:  cond = "dark"
#     elif br < 160: cond = "normal"
#     elif br < 220: cond = "bright"
#     else:          cond = "very_bright"
#     if sess is not None:
#         sess["lighting_state"] = {"condition": cond, "brightness": br,
#                                   "contrast": co, "dynamic_range": dy,
#                                   "is_side_lit": is_side, "is_backlit": is_back,
#                                   "is_overexposed": ov, "border_delta": bdelta}
#     return cond

# def enhance_for_lighting(face, cond):
#     if cond in ("very_dark", "dark", "backlit"):
#         lab = cv2.cvtColor(face, cv2.COLOR_BGR2LAB)
#         l, a, b = cv2.split(lab)
#         clip = 3.2 if cond in ("very_dark","backlit") else 2.4
#         l    = cv2.createCLAHE(clipLimit=clip, tileGridSize=(8,8)).apply(l)
#         enh  = cv2.cvtColor(cv2.merge([l,a,b]), cv2.COLOR_LAB2BGR)
#         g    = 1.35 if cond in ("backlit","very_dark") else 1.20
#         lut  = np.array([((i/255)**(1/g))*255 for i in range(256)], dtype=np.uint8)
#         return cv2.LUT(enh, lut)
    
#     if cond in ("overexposed", "very_bright"):
#         g   = 0.60 if cond == "overexposed" else 0.75
#         lut = np.array([((i/255)**g)*255 for i in range(256)], dtype=np.uint8)
#         dk  = cv2.LUT(face, lut)
#         lab = cv2.cvtColor(dk, cv2.COLOR_BGR2LAB)
#         l, a, b = cv2.split(lab)
#         l   = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8,8)).apply(l)

#         enhanced =  cv2.cvtColor(cv2.merge([l,a,b]), cv2.COLOR_LAB2BGR)

#         # Apply normalization to Final image

#         # enhanced = cv2.normalize(enhanced, None, alpha=0, beta=255, norm_type=cv2.NORM_MINMAX)
#         enhanced = cv2.convertScaleAbs(enhanced, alpha=1.0, beta=0)

#         return enhanced
    
#     return face

# def check_face_quality(face, cond, sess=None):
#     gray  = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
#     br    = float(np.mean(gray))
#     co    = float(np.std(gray))
#     dy    = float(np.percentile(gray,90) - np.percentile(gray,10))
#     thr   = {"very_dark":0.7,"dark":0.8,"normal":1.2,"bright":1.3,
#              "very_bright":1.4,"overexposed":0.6,"side_lit":0.9,"backlit":0.7}
#     ms    = thr.get(cond, 1.2)
#     sh    = float(cv2.Laplacian(gray, cv2.CV_64F).var())
#     if sh < ms and cond in ("very_dark","dark","backlit","side_lit","overexposed"):
#         eq = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8)).apply(gray)
#         sh = max(sh, float(cv2.Laplacian(eq, cv2.CV_64F).var()))
#     if sh < ms:
#         return False, "Focus camera or clean lens"
#     if cond == "overexposed":
#         return True, "Good"
#     minb = Config.MIN_BRIGHTNESS
#     if cond in ("very_dark","dark","side_lit","backlit"):
#         if co >= Config.MIN_LOCAL_CONTR and dy >= Config.MIN_DYN_RANGE:
#             minb = 5
#     if br < minb:
#         return False, "Too dark"
#     return True, "Good"

# # ══════════════════════════════════════════════════════════════════════════════
# # Heuristic anti-spoof detectors
# # ══════════════════════════════════════════════════════════════════════════════
# def _detect_photo(face_crop, sess):

#     if sess.get("relax_spoof"):
#         return {"score" : 0, "is_photo": False, "reasons": []}


#     score = 0; reasons = []; cfs = []
#     gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
#     sess.setdefault("photo_dets", deque(maxlen=10))

#     _, br = cv2.threshold(gray, 228, 255, cv2.THRESH_BINARY)
#     cnts, _ = cv2.findContours(br, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#     gs = [cv2.contourArea(c) for c in cnts
#           if 15 < cv2.contourArea(c) < 1000 and cv2.arcLength(c,True) > 0 and
#           4*np.pi*cv2.contourArea(c)/(cv2.arcLength(c,True)**2) > 0.3]
#     if len(gs) >= Config.GLOSSY_CNT_THR:
#         score += 30; reasons.append("glossy"); cfs.append(0.8)

#     hch = cv2.cvtColor(face_crop, cv2.COLOR_BGR2HSV)[:,:,0]
#     mag = np.abs(np.fft.fftshift(np.fft.fft2(hch)))
#     r, c = hch.shape; cr, cc = r//2, c//2
#     mk  = np.zeros((r,c), dtype=np.uint8)
#     cv2.circle(mk,(cc,cr),75,1,-1); cv2.circle(mk,(cc,cr),6,0,-1)
#     pr  = float(np.sum(mag*mk))/(float(np.sum(mag))+1e-6)
    
#     # if pr > Config.PRINTER_FREQ_THR:
#     #     score += 40; reasons.append("printer"); cfs.append(0.85)

#     thr = Config.PRINTER_FREQ_THR

#     # Adjust for mobile cameras

#     if sess.get("device") == "mobile":
#         thr += 0.05 # increase tolerance for mobile cameras

#     if pr > thr:
#         score += 40; reasons.append("printer"); cfs.append(0.85)

    

#     lap = cv2.Laplacian(gray, cv2.CV_64F)
#     tv, tu = np.var(lap), np.std(lap)
#     if 35 < tv < 400 and 7 < tu < 28:
#         score += 25; reasons.append("paper_tex"); cfs.append(0.7)

#     edges = cv2.Canny(gray, 40, 140)
#     if "prev_edges" in sess:
#         ec = float(np.sum(cv2.absdiff(edges,sess["prev_edges"])>0)) / edges.size
#         # if ec < 0.035:  
#         #     score += 25; reasons.append("static_edges"); cfs.append(0.80)

#         thr_ec = 0.035

#         if sess.get("device") == "mobile":
#             thr_ec += 0.015 # increase tolerance for mobile cameras

#         if sess.get("far_face"):
#             thr_ec += 0.02

#         if ec < thr_ec:  
#             score += 25; reasons.append("static_edges"); cfs.append(0.80)    
#     sess["prev_edges"] = edges.copy()

#     hf = cv2.cvtColor(face_crop, cv2.COLOR_BGR2HSV)
#     if np.std(hf[:,:,0]) < 15 and np.std(hf[:,:,1]) < 20:
#         score += 20; reasons.append("flat_color"); cfs.append(0.6)

#     sess["photo_dets"].append({"s": score, "n": len(reasons)})
#     if len(sess["photo_dets"]) >= 5:
#         sc_arr = [d["s"] for d in sess["photo_dets"]]
#         if np.mean(sc_arr) > 45 and np.std(sc_arr) < 15:
#             score += 20; reasons.append("consistent"); cfs.append(0.9)

#     ac = float(np.mean(cfs)) if cfs else 0.0
#     is_photo = (
#         (score >= 100 and len(reasons) >= 4 and ac >= 0.82) or
#         (score > Config.PHOTO_SCORE_THR and len(reasons) >= Config.PHOTO_MIN_IND and ac > 0.55)
#     )

#     if sess.get("far_face"):
#         score *= 0.7

#     return {"score": score, "is_photo": is_photo, "reasons": reasons,
#             "indicator_count": len(reasons), "confidence": ac, "printer_ratio": pr}

# def _detect_screen(face_crop, sess):

#     if sess.get("relax_spoof"):
#         return {"score": 0, "is_photo": False, "reasons": []} 


#     score = 0; reasons = []
#     gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    
#     _, bright = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY)
#     bright_pixels = np.sum(bright > 0)
#     if bright_pixels > 800: 
#         score += 25; reasons.append("screen_glare")

#     mag   = np.abs(np.fft.fftshift(np.fft.fft2(gray)))
#     rows, cols = gray.shape; cr, cc = rows//2, cols//2
#     mh    = np.zeros((rows,cols), dtype=np.uint8)
#     cv2.circle(mh,(cc,cr),100,1,-1); cv2.circle(mh,(cc,cr),60,0,-1)
#     mr    = float(np.sum(mag*mh))/(float(np.sum(mag))+1e-6)
    
#     if mr > Config.MOIRE_THR:
#         score += 40; reasons.append("moire")
#     if score > 35:
#         ac = cv2.matchTemplate(gray, gray[1:,1:], cv2.TM_CCOEFF_NORMED)
#         if np.max(ac) > 0.98:
#             score += 30; reasons.append("pixel_grid")
            
#     if "prev_scr_br" in sess:
#         bd = abs(float(np.mean(gray)) - sess["prev_scr_br"])
#         if 2.0 < bd < 5.0:
#             sess["flicker"] = sess.get("flicker",0)+1
#             if sess["flicker"] > 8:
#                 score += 25; reasons.append("flicker")
                
#     rp = np.mean(gray.astype(np.float32), axis=1); rp -= np.mean(rp)
#     if rp.size > 8:
#         sp = np.abs(np.fft.rfft(rp))
#         if sp.size > 3:
#             hf = sp[3:]
#             if float(np.max(hf))/(float(np.mean(hf))+1e-6) > 3.8:
#                 score += 25; reasons.append("banding")
                
#     sess["prev_scr_br"] = float(np.mean(gray))
#     is_screen = score >= Config.SCREEN_SCORE_THR and len(reasons) >= 2
#     return {"score": score, "is_screen": is_screen, "reasons": reasons, "moire": mr}

# def _detect_replay(face_crop, sess):
#     score = 0; reasons = []
#     gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
#     bv = [np.var(gray[i:i+8,j:j+8]) for i in range(0,gray.shape[0]-8,8) for j in range(0,gray.shape[1]-8,8)]
#     if np.std(bv) < 60:
#         score += 30; reasons.append("compression")
#     if "prev_rep" in sess:
#         mm = float(np.mean(cv2.absdiff(gray, sess["prev_rep"])))
#         sess.setdefault("mot_h", deque(maxlen=10)).append(mm)
#         if len(sess["mot_h"]) >= 10:
#             if np.var(list(sess["mot_h"])) < 2.0:
#                 score += 35; reasons.append("smooth_motion")
#             ma = np.array(sess["mot_h"], dtype=np.float32) - np.mean(sess["mot_h"])
#             dn = float(np.sum(ma*ma))+1e-6
#             for lag in (2,3,4,5):
#                 if ma.size>lag and float(np.sum(ma[:-lag]*ma[lag:]))/dn > 0.82:
#                     score += 25; reasons.append("periodic"); break
#     sm   = cv2.resize(gray,(24,24),interpolation=cv2.INTER_AREA)
#     sig  = (sm > float(np.median(sm))).astype(np.uint8).flatten()
#     sess.setdefault("rep_sigs", deque(maxlen=30)).append(sig)
#     lh = False
#     if len(sess["rep_sigs"]) >= 14:
#         lh = min((float(np.mean(sig != sess["rep_sigs"][-1-lg]))
#                   for lg in (6,7,8,9,10,11,12) if len(sess["rep_sigs"])>lg),
#                  default=1.0) < 0.055
#     sess["loop_hits"] = (sess.get("loop_hits",0)+1) if lh else max(0,sess.get("loop_hits",0)-1)
#     if sess["loop_hits"] >= 2:
#         score += 45; reasons.append("loop")
#     if "prev_sig" in sess:
#         sess.setdefault("ham_h", deque(maxlen=12)).append(float(np.mean(sig!=sess["prev_sig"])))
#         if len(sess["ham_h"])>=8 and sum(1 for h in sess["ham_h"] if h<0.020)>=4:
#             score += 30; reasons.append("frame_repeat")
#     sess["prev_sig"] = sig; sess["prev_rep"] = gray.copy()
#     is_r = (("loop" in reasons and ("frame_repeat" in reasons or "periodic" in reasons)) or
#             (score>=85 and len(reasons)>=2) or
#             (score>=Config.REPLAY_SCORE_THR and len(reasons)>=2))
#     return {"score": score, "is_replay": is_r, "reasons": reasons}

# # ══════════════════════════════════════════════════════════════════════════════
# # Landmarks & physics
# # ══════════════════════════════════════════════════════════════════════════════
# def extract_landmarks_and_physics(face_crop, bbox_size):
#     rgb = cv2.cvtColor(face_crop, cv2.COLOR_BGR2RGB)
#     with _mp_lock:
#         res = face_mesh.process(rgb)
#     if not res.multi_face_landmarks:
#         return None
#     lm   = res.multi_face_landmarks[0].landmark
#     H, W = face_crop.shape[:2]
#     nt   = np.array([lm[1].x, lm[1].y])
#     lc   = np.array([lm[234].x, lm[234].y])
#     rc   = np.array([lm[454].x, lm[454].y])
#     fw   = np.linalg.norm(lc - rc)
#     nw   = np.linalg.norm(np.array([lm[49].x,lm[49].y]) - np.array([lm[279].x,lm[279].y]))

#     def _ear(idx):
#         v  = np.linalg.norm(np.array([lm[idx[1]].x*W,lm[idx[1]].y*H]) -
#                             np.array([lm[idx[5]].x*W,lm[idx[5]].y*H]))
#         he = np.linalg.norm(np.array([lm[idx[0]].x*W,lm[idx[0]].y*H]) -
#                             np.array([lm[idx[3]].x*W,lm[idx[3]].y*H]))
#         return v / (he + 1e-6)

#     el   = _ear([33,159,158,133,153,145])
#     er   = _ear([362,386,385,263,380,374])
#     lew  = np.linalg.norm(np.array([lm[33].x,lm[33].y]) - np.array([lm[133].x,lm[133].y]))
#     rew  = np.linalg.norm(np.array([lm[362].x,lm[362].y]) - np.array([lm[263].x,lm[263].y]))
#     asym = abs(np.linalg.norm(lc-nt)-np.linalg.norm(rc-nt)) / (fw+1e-6)
#     yaw  = (nt[0] - (lc[0]+rc[0])/2) / (fw+1e-6)

#     return {"nose": nt, "face_width": fw, "fisheye_ratio": nw/(fw+1e-6),
#             "eye_ratio": lew/(rew+1e-6), "ear_left": el, "ear_right": er,
#             "asymmetry": asym, "bbox_size": bbox_size, "yaw_estimate": yaw,
#             "all_landmarks": lm}

# def detect_blinks(sess, ear_l, ear_r):
#     """
#     FIX #2: Blink state is now properly initialized in app.py reset_session_data(),
#     so this function won't suffer from persistent state across sessions.
#     """
#     sess.setdefault("blink_state", "open")
#     sess.setdefault("blink_cnt",   0)
#     sess.setdefault("blink_frm",   0)
#     ear = (ear_l + ear_r) / 2.0
#     if sess["blink_state"] == "open":
#         if ear < 0.18: sess["blink_state"]="closing"; sess["blink_frm"]=1
#     else:
#         sess["blink_frm"] += 1
#         if ear >= 0.18:
#             if 1 <= sess["blink_frm"] <= 10: sess["blink_cnt"] += 1
#             sess["blink_state"]="open"; sess["blink_frm"]=0
#     return {"count": sess["blink_cnt"]}

# def detect_micro_movements(sess, physics):
#     sess.setdefault("micro_h",  deque(maxlen=20))
#     sess.setdefault("micro_d",  deque(maxlen=15))
#     lm = physics.get("all_landmarks")
#     if not lm:
#         return {"has_micro": False, "consistency": 0.0, "raw_dets": 0}
#     nt = physics["nose"]
#     le = np.array([(lm[33].x+lm[133].x)/2, (lm[33].y+lm[133].y)/2])
#     re = np.array([(lm[362].x+lm[263].x)/2,(lm[362].y+lm[263].y)/2])
#     mc = np.array([(lm[61].x+lm[291].x)/2, (lm[61].y+lm[291].y)/2])
#     sess["micro_h"].append({"n":nt,"le":le,"re":re,"m":mc})
#     if len(sess["micro_h"]) < Config.MICRO_FRAMES_MIN:
#         return {"has_micro": False, "consistency": 0.0, "raw_dets": 0}
#     N  = np.array([h["n"]  for h in sess["micro_h"]])
#     LE = np.array([h["le"] for h in sess["micro_h"]])
#     RE = np.array([h["re"] for h in sess["micro_h"]])
#     M  = np.array([h["m"]  for h in sess["micro_h"]])
#     dets = []
#     if Config.MICRO_VAR_LO < np.var(np.diff(N[:,1])) < 0.026:
#         dets.append("breath")
#     all_p = np.concatenate([N,LE,RE,M])
#     mv = np.var(np.diff(all_p, axis=0))
#     if Config.MICRO_VAR_LO < mv < Config.MICRO_VAR_HI:
#         dets.append("tremor")
#     ec = (LE+RE)/2.0
#     if len(ec)>3 and np.sum(np.linalg.norm(np.diff(ec,axis=0),axis=1)>0.0003)>=1:
#         dets.append("saccade")
#     fc_pt = (N+M)/2.0
#     if 0.00003 < np.var(np.diff(fc_pt,axis=0)) < 0.016:
#         dets.append("nat_var")
#     ov = np.var(np.diff(N,axis=0))
#     ms2= np.linalg.norm(np.mean(np.diff(N,axis=0),axis=0))
#     if 0.00008 < ov < 0.015 and ms2 > 0.00008:
#         dets.append("movement")
#     sess["micro_d"].append(bool(dets))
#     cons = (float(np.mean(list(sess["micro_d"])))
#             if len(sess["micro_d"]) >= Config.MICRO_FRAMES_MIN else 0.0)
#     return {"has_micro": cons >= Config.MICRO_CONSISTENCY and bool(dets),
#             "consistency": cons, "raw_dets": len(dets)}

# def detect_biological_motion(sess, physics):
#     sess.setdefault("bio_h", deque(maxlen=12))
#     sess["bio_h"].append(physics["nose"])
#     if len(sess["bio_h"]) < 4:
#         return False
#     pts = np.array(sess["bio_h"])
#     vel = np.linalg.norm(np.diff(pts,axis=0),axis=1)
#     acc = np.diff(vel)
#     return float(np.std(vel)) > 0.00020 and float(np.std(acc)) > 0.00012

# def analyze_motion_state(sess, physics):
#     sess.setdefault("phys_h",  deque(maxlen=15))
#     sess.setdefault("tot_d",   0.0)
#     sess.setdefault("mot_det", False)
#     sess["phys_h"].append(physics)
#     runtime = get_runtime_profile(sess)
#     required_frames = int(runtime["required_frames"])
#     if len(sess["phys_h"]) > 1:
#         d = np.linalg.norm(physics["nose"] - sess["phys_h"][-2]["nose"])
#         sess["tot_d"] += d
#         if d > Config.MIN_MOTION_THR: sess["mot_det"] = True
#     # OLD:
#     # if len(sess["phys_h"]) < Config.REQUIRED_FRAMES:
#     if len(sess["phys_h"]) < required_frames:
#         return {"has_motion": sess["mot_det"], "sufficient": False, "disp": sess["tot_d"]}
#     s = sess["phys_h"][0]; e = sess["phys_h"][-1]
#     nm = np.linalg.norm(e["nose"]-s["nose"])
#     return {"has_motion": nm>Config.MIN_MOTION_THR or sess["mot_det"],
#             "sufficient": True, "disp": nm, "start": s, "end": e}

# def detect_3d_geometry(sess, ms, is_dist):
#     empty = {"rot": False, "zoom": False, "yaw": 0.0, "par": 0.0,
#              "fish": 0.0, "strong": False}
#     if not ms["sufficient"]: return empty
#     s = ms["start"]; e = ms["end"]
#     par  = abs(e["eye_ratio"] - s["eye_ratio"])
#     rot  = par >= Config.PARALLAX_THR
#     yaw  = abs(e["yaw_estimate"] - s["yaw_estimate"])
#     if yaw >= Config.YAW_THR: rot = True
#     adelta = max(abs(h["asymmetry"]-s["asymmetry"]) for h in sess["phys_h"])
#     if adelta >= Config.ASYM_THR: rot = True
#     fish = abs(e["fisheye_ratio"] - s["fisheye_ratio"])
#     zoom = fish >= Config.FISHEYE_THR or (is_dist and fish >= Config.FISHEYE_THR*0.6)
#     strong = (par > Config.STRONG_3D_THR or yaw > Config.YAW_THR*1.5
#               or fish > Config.FISHEYE_THR*2)
#     return {"rot": rot, "zoom": zoom, "yaw": yaw, "par": par, "fish": fish, "strong": strong}

# def detect_linearity(sess, ms):
#     e = {"linear": False, "is_3d": False, "corr": 0.0, "err": 0.0}
#     if not ms["sufficient"]: return e
#     hist = list(sess["phys_h"])
#     fws  = [h["face_width"] for h in hist]
#     nws  = [np.linalg.norm(np.array([h["all_landmarks"][49].x, h["all_landmarks"][49].y]) -
#                            np.array([h["all_landmarks"][279].x,h["all_landmarks"][279].y]))
#             for h in hist]
#     if len(fws) < max(5, Config.REQUIRED_FRAMES-1): return e
#     fw = np.array(fws); nw = np.array(nws)
#     sl, ic = np.polyfit(fw, nw, 1)
#     err    = float(np.std(nw - (sl*fw+ic)))
#     corr   = float(np.corrcoef(fw,nw)[0,1])
#     return {"linear": corr>Config.LINEARITY_CORR and err<Config.LINEARITY_ERR_MAX,
#             "is_3d": err>0.0006, "corr": corr, "err": err}

# def _rigid(sess, p):
#     sess.setdefault("rig_h", deque(maxlen=8))
#     lm = p["all_landmarks"]
#     le = np.array([lm[33].x,lm[33].y]); re = np.array([lm[263].x,lm[263].y])
#     ns = np.array([lm[1].x,lm[1].y]);   mo = np.array([lm[13].x,lm[13].y])
#     ed = np.linalg.norm(le-re)
#     sess["rig_h"].append((np.linalg.norm(ns-le)/(ed+1e-6),
#                           np.linalg.norm(mo-ns)/(ed+1e-6)))
#     if len(sess["rig_h"]) < 6: return False
#     return np.var(np.array(sess["rig_h"]),axis=0).mean() < 0.00002

# def _affine(sess, p):
#     lm  = p["all_landmarks"]
#     idx = [33,263,1,61,291,199,234,454]
#     cur = np.array([[lm[i].x,lm[i].y] for i in idx], dtype=np.float32)
#     if "aff_pr" not in sess:
#         sess["aff_pr"] = cur; sess.setdefault("aff_h", deque(maxlen=8)); return False
#     pr = sess["aff_pr"]; sess["aff_pr"] = cur
#     M, _ = cv2.estimateAffinePartial2D(pr, cur, method=cv2.LMEDS)
#     if M is None: sess["aff_h"].append(False); return False
#     pred = cv2.transform(pr[None,:,:], M)[0]
#     ok   = (float(np.mean(np.linalg.norm(cur-pr,axis=1)))>0.004 and
#             float(np.mean(np.linalg.norm(pred-cur,axis=1)))<0.0015)
#     sess["aff_h"].append(ok)
#     return float(np.mean(sess["aff_h"])) >= 0.70 if len(sess["aff_h"])>=5 else False

# def _planar(sess, p):
#     sess.setdefault("pln_h", deque(maxlen=6))
#     lm = p["all_landmarks"]
#     ns = np.array([lm[1].x,lm[1].y]); le = np.array([lm[234].x,lm[234].y]); re = np.array([lm[454].x,lm[454].y])
#     fw = np.linalg.norm(le-re)
#     sess["pln_h"].append(np.linalg.norm(ns-(le+re)/2)/(fw+1e-6))
#     return np.std(np.array(sess["pln_h"]))<0.0015 if len(sess["pln_h"])>=5 else False

# def _translation(sess, p):
#     sess.setdefault("trn_h", deque(maxlen=6))
#     lm = p["all_landmarks"]
#     ns = np.array([lm[1].x,lm[1].y])
#     sess["trn_h"].append([np.linalg.norm(np.array([lm[33].x,lm[33].y])-ns),
#                           np.linalg.norm(np.array([lm[263].x,lm[263].y])-ns),
#                           np.linalg.norm(np.array([lm[152].x,lm[152].y])-ns)])
#     if len(sess["trn_h"]) < 5: return False
#     h = np.array(sess["trn_h"]); n = h/(h.mean(axis=1,keepdims=True)+1e-6)
#     return np.var(n) < 0.0005

# def _zoom_photo(sess, p, meta):
#     """
#     FIX #2, #6: Adjusted zoom detection thresholds to prevent false positives
#     from normal user movements like leaning back or slight head tilts.
#     New thresholds:
#     - ZOOM_SC_CHANGE: 0.25 (was 0.18) - require 25% face size change
#     - ZOOM_SC_CONSIST: 0.78 (was 0.72) - require 78% monotonic direction
#     - ZOOM_YAW_SPAN: 0.020 (was 0.035) - stricter yaw span
#     - ZOOM_EYE_SPAN: 0.012 (was 0.016) - stricter eye ratio change
#     - ZOOM_FISH_SPAN: 0.005 (was 0.007) - stricter fisheye change
#     """
#     sess.setdefault("zm_h", deque(maxlen=8))
#     sess["zm_h"].append({"fr": float(meta.get("face_ratio",0)),
#                          "y":  float(p.get("yaw_estimate",0)),
#                          "e":  float(p.get("eye_ratio",0)),
#                          "f":  float(p.get("fisheye_ratio",0))})
#     if len(sess["zm_h"]) < 6: return False
#     h = list(sess["zm_h"])
#     R = np.array([x["fr"] for x in h], dtype=np.float32)
#     Y = np.array([x["y"]  for x in h], dtype=np.float32)
#     E = np.array([x["e"]  for x in h], dtype=np.float32)
#     F = np.array([x["f"]  for x in h], dtype=np.float32)
#     rsc = abs(R[-1]-R[0])/max(R[0],1e-6)
#     d = np.diff(R); nz = d[np.abs(d)>1e-5]
#     if nz.size < 4: return False
#     sc = max(float(np.mean(nz>0)), float(np.mean(nz<0)))
#     return (rsc>Config.ZOOM_SC_CHANGE and sc>Config.ZOOM_SC_CONSIST and
#             float(np.max(Y)-np.min(Y))<Config.ZOOM_YAW_SPAN and
#             float(np.max(E)-np.min(E))<Config.ZOOM_EYE_SPAN and
#             float(np.max(F)-np.min(F))<Config.ZOOM_FISH_SPAN)

# def _tex_static(sess, face_crop):
#     gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
#     sess.setdefault("tex_h", deque(maxlen=6))
#     sess["tex_h"].append(float(np.mean(np.abs(cv2.Laplacian(gray,cv2.CV_64F)))))
#     return np.std(np.array(sess["tex_h"])) < 0.15 if len(sess["tex_h"])>=5 else False


# def detect_camera_profile(face):
#     gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)

#     brightness = np.mean(gray)
#     sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()

#     if brightness < 60:
#         return "low_light"
#     elif brightness > 200:
#         return "overexposed"
#     elif sharpness < 50:
#         return "low_quality"
#     elif sharpness > 300:
#         return "over_sharp"
#     else:
#         return "normal"
    

# # ══════════════════════════════════════════════════════════════════════════════
# # MiniFASNet 
# # ══════════════════════════════════════════════════════════════════════════════
# def check_spoof_onnx(original_frame, bbox):
#     """
#     FIX #7: Added proper coordinate validation and fallback handling.
#     If original_frame has different dimensions than expected, validate bbox
#     coordinates are correct. If bbox is out of bounds for the frame, return
#     live probability 1.0 (conservative) and log the error.
#     """
#     if spoof_session is None or original_frame is None or original_frame.size == 0:
#         return 1.0
    
#     try:
#         x, y, bw, bh = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
#         H, W = original_frame.shape[:2]
        
#         # FIX #7: Validate bbox is in original frame coordinate space
#         if not (0 <= x < W and 0 <= y < H):
#             logger.warning(
#                 f"Spoof check bbox out of bounds: bbox=({x},{y},{bw},{bh}) "
#                 f"but frame is {W}x{H}. Returning conservative live_prob=1.0"
#             )
#             return 1.0
        
#         cx = x + bw//2; cy = y + bh//2
#         nw = int(bw * 2.2); nh = int(bh * 2.2)
#         x1 = cx - nw//2; y1 = cy - nh//2; x2 = x1 + nw; y2 = y1 + nh
        
#         # Validate cropping boundaries
#         if not (0 <= x1 < W and 0 <= y1 < H and x2 > 0 and y2 > 0):
#             logger.warning(f"Spoof check crop out of bounds, returning live_prob=1.0")
#             return 1.0
        
#         # Apply safe padding
#         pl = max(0, -x1)
#         pt = max(0, -y1)
#         pr2 = max(0, x2 - W)
#         pb = max(0, y2 - H)
        
#         crop = original_frame[max(0,y1):min(H,y2), max(0,x1):min(W,x2)]
#         if crop.size == 0:
#             logger.debug(f"Spoof check crop empty, returning live_prob=1.0")
#             return 1.0
        
#         if pl or pt or pr2 or pb:
#             crop = cv2.copyMakeBorder(crop, pt, pb, pl, pr2, cv2.BORDER_REPLICATE)
        
#         img = cv2.resize(crop, (80, 80), interpolation=cv2.INTER_LINEAR)
#         img = img.astype(np.float32)
#         img = np.ascontiguousarray(img.transpose(2, 0, 1))[np.newaxis]
        
#         out = spoof_session.run(None, {_SPOOF_INPUT_NAME: img})[0][0]
#         e = np.exp(out - out.max())
#         p = e / e.sum()
        
#         live_prob = float(p[1]) if len(p) > 1 else 1.0
#         return live_prob
        
#     except Exception as err:
#         logger.warning(f"Spoof ONNX error: {err}, returning conservative 1.0")
#         return 1.0

# # ══════════════════════════════════════════════════════════════════════════════
# # ArcFace eye alignment
# # ══════════════════════════════════════════════════════════════════════════════
# def align_face_for_arcface(original_frame, left_eye, right_eye, output_size=112):
#     """
#     FIX #8: Removed unused parameter. This function aligns a face for ArcFace
#     based on eye positions in the original frame coordinate system.
#     """
#     try:
#         lx, ly = float(left_eye[0]), float(left_eye[1])
#         rx, ry = float(right_eye[0]), float(right_eye[1])
        
#         dx = rx - lx
#         dy = ry - ly
#         angle = float(np.degrees(np.arctan2(dy, dx)))
        
#         ecx = (lx + rx) * 0.5
#         ecy = (ly + ry) * 0.5
#         H, W = original_frame.shape[:2]
        
#         M = cv2.getRotationMatrix2D((ecx, ecy), angle, 1.0)
        
#         rot = cv2.warpAffine(original_frame, M, (W, H),
#                              flags=cv2.INTER_LINEAR,
#                              borderMode=cv2.BORDER_REPLICATE)
        
#         ed = float(np.hypot(dx, dy))
#         cs = max(int(ed * 3.4), output_size)
#         cx = int(ecx)
#         cy = int(ecy + ed * 0.30)
#         half = cs // 2
#         x1 = cx - half
#         y1 = cy - half
#         x2 = cx + half
#         y2 = cy + half
        
#         pl = max(0, -x1)
#         pt = max(0, -y1)
#         pr2 = max(0, x2 - W)
#         pb = max(0, y2 - H)
#         crop = rot[max(0, y1):min(H, y2), max(0, x1):min(W, x2)]
        
#         if crop.size == 0:
#             return None
        
#         if pl or pt or pr2 or pb:
#             crop = cv2.copyMakeBorder(crop, pt, pb, pl, pr2, cv2.BORDER_REPLICATE)
        
#         return cv2.resize(crop, (output_size, output_size), interpolation=cv2.INTER_LINEAR)
#     except Exception as e:
#         logger.error(f"Alignment crashed: {e}")
#         return None

# # ══════════════════════════════════════════════════════════════════════════════
# # Liveness scorer
# # ══════════════════════════════════════════════════════════════════════════════
# class LivenessScorer:
#     W = {
#         "bio":       35, "con_micro": 30, "depth":     25,
#         "rotation":  20, "parallax":  15, "any_3d":    15,
#         "blink":     10, "strong_yaw":10, "strong_3d": 25,
#         "any_micro": 15, "ai_bonus":  40, 
#         "no_photo":  15, "no_screen":  5, "no_replay":  5,
#         "photo":   -150, "screen":   -30, "replay":   -30,
#         "linear":   -60, "no_depth": -20, "static":   -25,
#         "rigid":   -120, "planar":  -140, "tex_st":  -130,
#         "trans":   -160,
#     }

#     def score(self, sig):
#         total = sum(self.W[k] for k,v in sig.items() if v and k in self.W)
#         total = max(0, min(100, total))
#         live_ev = any([sig.get("bio"), sig.get("con_micro"), sig.get("depth"),
#                        sig.get("rotation"), sig.get("strong_3d"), sig.get("any_micro"), sig.get("ai_bonus")])
#         photo = sig.get("photo", False)
        
#         is_static = (sig.get("static") and not sig.get("con_micro")
#                      and not sig.get("any_micro") and not sig.get("bio"))
                     
#         if photo:
#             dec = "REJECT"; total = 0
#         elif is_static and not live_ev:
#             dec = "REJECT"; total = min(total, 20)
#         elif not live_ev and total < 20:
#             dec = "REJECT"
#         elif total >= Config.ACCEPT_SCORE and live_ev:
#             dec = "ACCEPT"
#         elif total >= Config.REVIEW_SCORE:
#             dec = "REVIEW"
#         else:
#             dec = "REJECT"
#         return {"score": total, "decision": dec, "live_ev": live_ev}

# def _compute_spoof_risk(sess):
#     """
#     Returns 0-3. Catches AI doubt, heuristics, and perfectly flat surfaces.
    
#     FIX #7: Improved AI history averaging. Now requires minimum samples
#     before trusting the AI average, preventing single-frame glitches.
#     """
#     risk = 0

#     ai_hist = list(sess.get("ai_h", []))
    
#     # FIX #7: Require minimum AI history before using it for risk assessment
#     if len(ai_hist) >= 2:
#         avg_ai = float(np.mean(ai_hist[-4:]))
#     else:
#         avg_ai = 1.0  # Conservative default if insufficient history

#     # Strict AI gate to protect against false spoof accusations
#     if avg_ai < 0.20:
#         risk += 3
#     elif avg_ai < 0.50:
#         risk += 2
#     elif avg_ai < 0.70:
#         risk += 1

#     pr = sess.get("last_pr", {})
#     sr = sess.get("last_sr", {})
#     rr = sess.get("last_rr", {})

#     if pr.get("is_photo"):
#         risk += 3
#     if sr.get("is_screen"):
#         risk += 2
#     if rr.get("is_replay"):
#         risk += 2

#     # --- THE PRINTED IMAGE DETECTOR ---
#     surf_votes = sess.get("_spoof_surf_votes", 0)
#     has_parallax = sess.get("last_parallax", True)
    
#     if surf_votes >= 2 and not has_parallax:
#         risk += 3  # It's a flat object!
#     # ----------------------------------

#     return min(risk, 3)

# # ══════════════════════════════════════════════════════════════════════════════
# # MAIN LIVENESS PIPELINE
# # ══════════════════════════════════════════════════════════════════════════════
# def check_liveness_production(face_crop, bbox_metadata, sess, original_frame=None):
#     """
#     Main liveness check pipeline. Returns (is_live, status_message).
    
#     Fixes applied:
#     - FIX #2: Zoom thresholds increased to prevent false positives
#     - FIX #3: ai_h properly initialized in reset_session_data()
#     - FIX #6: Proper bbox coordinate validation
#     - FIX #7: Minimum AI samples before early accept
#     """
#     if sess.get("liveness_start") is None:
#         sess["liveness_start"] = time.time()
#         sess["frame_cnt"]  = 0
#         sess["proc_cnt"]   = 0
#         return False, "Initializing..."

#     sess["frame_cnt"] = sess.get("frame_cnt",0) + 1
#     elapsed = time.time() - sess["liveness_start"]
#     runtime = get_runtime_profile(sess)

#     # OLD:
#     # if elapsed > Config.GLOBAL_TIMEOUT:
#     if elapsed > float(runtime["global_timeout"]):
#         return False, "Timeout - Try Again"

#     effective_frame_skip = max(1, int(runtime["frame_skip"]))

#     # OLD:
#     # if Config.FRAME_SKIP > 1 and sess["frame_cnt"] % Config.FRAME_SKIP != 0:
#     if effective_frame_skip > 1 and sess["frame_cnt"] % effective_frame_skip != 0:
#         return sess.get("last_r", (False, "Processing..."))

#     sess["proc_cnt"] = sess.get("proc_cnt",0) + 1

#     lighting = analyze_lighting(face_crop, sess)
#     ls       = sess.get("lighting_state", {})
#     br       = float(ls.get("brightness", 255))

#     # --- STRICT LIGHTING GATES ---
#     if br < 35.0 or lighting == "very_dark":
#         r = (False, "🌙 Too dark — please step into better light")
#         sess["last_r"] = r
#         return r
        
#     if br > 230.0 or lighting in ("overexposed", "very_bright"):
#         r = (False, "☀️ Too bright — please avoid harsh light")
#         sess["last_r"] = r
#         return r
#     # ----------------------------------

#     enhanced = enhance_for_lighting(face_crop, lighting)
#     q_ok, q_msg = check_face_quality(enhanced, lighting, sess)
#     if not q_ok:
#         sess["bad_q"] = sess.get("bad_q",0)+1
#         if sess["bad_q"] > 25:
#             r=(False,q_msg)
#             sess["last_r"]=r
#             return r
#     else:
#         sess["bad_q"] = 0

#     physics = extract_landmarks_and_physics(enhanced, bbox_metadata["size"])

#     if physics is None:
#         sess["noface_s"] = sess.get("noface_s",0)+1
#         stk = sess["noface_s"]
#         if stk >= Config.NO_FACE_FRAMES:
#             r=(False,"❌ No valid face detected")
#             sess["last_r"]=r
#             return r
#         if stk >= 4:
#             for k in ["phys_h","tot_d","mot_det","micro_h","micro_d","bio_h",
#                       "pln_h","trn_h","rig_h","aff_pr","aff_h","zm_h","rep_sigs",
#                       "mot_h","loop_hits","ham_h","prev_sig","photo_s","screen_s",
#                       "replay_s","dist_ps","phone_ps","zoom_ps","pm_s","llp_s",
#                       "llr_s","llv_s","spoof_av","prev_edges","prev_scr_br",
#                       "prev_rep","flicker","photo_dets"]:
#                 sess.pop(k, None)
#         r=(False,"Align face with camera" if stk>8 else "Face lost")
#         sess["last_r"]=r
#         return r
#     else:
#         sess["noface_s"] = 0
#         sess["last_physics"] = physics

#     blink_r = detect_blinks(sess, physics["ear_left"], physics["ear_right"])
#     micro_r = detect_micro_movements(sess, physics)
#     bio_mot = detect_biological_motion(sess, physics)

#     rigid_a = _rigid(sess, physics)
#     aff_a   = _affine(sess, physics)
#     plan_a  = _planar(sess, physics)
#     tex_a   = _tex_static(sess, enhanced)
#     tran_a  = _translation(sess, physics)
#     zoom_a  = _zoom_photo(sess, physics, bbox_metadata)

#     is_dist = bbox_metadata["face_ratio"] < Config.DIST_USER_THR

#     # OLD:
#     # run_heavy = (sess["proc_cnt"] % Config.SPOOF_EVERY_N == 0)
#     run_heavy = (sess["proc_cnt"] % max(1, int(runtime["spoof_every_n"])) == 0)
#     if run_heavy:
#         # FIX #6: Ensure original_frame is properly passed
#         _fr = original_frame if original_frame is not None else face_crop
#         _bbox = bbox_metadata.get("bbox",(0,0,face_crop.shape[1],face_crop.shape[0]))
        
#         # Only use bbox if we have the original frame; otherwise skip AI check conservatively
#         if original_frame is not None:
#             ai_live = check_spoof_onnx(_fr, _bbox)
#         else:
#             ai_live = 1.0  # Conservative: assume live if no original frame
        
#         sess.setdefault("ai_h", deque(maxlen=Config.AI_HIST_LEN)).append(ai_live)
#         sess["last_ai"] = ai_live

#         pr  = _detect_photo(face_crop, sess)
#         pre = _detect_photo(enhanced, sess)
#         pr  = pr  if pr.get("score",0)  >= pre.get("score",0)  else pre
#         pr["is_photo"]         = bool(pr.get("is_photo")  or pre.get("is_photo"))
#         pr["indicator_count"]  = max(pr.get("indicator_count",0), pre.get("indicator_count",0))
#         pr["confidence"]       = max(pr.get("confidence",0.0),    pre.get("confidence",0.0))

#         rr  = _detect_replay(face_crop, sess)
#         rre = _detect_replay(enhanced, sess)
#         rr  = rr  if rr.get("score",0)  >= rre.get("score",0)  else rre
#         rr["is_replay"] = bool(rr.get("is_replay") or rre.get("is_replay"))
#         rr["score"]     = max(rr.get("score",0), rre.get("score",0))

#         sr  = _detect_screen(face_crop, sess)
#         sre = _detect_screen(enhanced, sess)
#         sr  = sr  if sr.get("score",0)  >= sre.get("score",0)  else sre
#         sr["is_screen"] = bool(sr.get("is_screen") or sre.get("is_screen"))
#         sr["score"]     = max(sr.get("score",0), sre.get("score",0))

#         sess["last_pr"] = pr
#         sess["last_sr"] = sr
#         sess["last_rr"] = rr
#     else:
#         ai_live = sess.get("last_ai", 1.0)
#         pr  = sess.get("last_pr", {"is_photo":False,"indicator_count":0,"confidence":0,"score":0})
#         sr  = sess.get("last_sr", {"is_screen":False,"score":0})
#         rr  = sess.get("last_rr", {"is_replay":False,"score":0})

#     ms   = analyze_motion_state(sess, physics)
#     geom = detect_3d_geometry(sess, ms, is_dist)
#     linr = detect_linearity(sess, ms)

#     sess["last_linear"] = linr["linear"]
#     sess["last_parallax"] = geom["par"] > Config.PARALLAX_THR
    
#     surf_votes = sum([plan_a, rigid_a, aff_a, tran_a, tex_a, zoom_a])
#     sess["_spoof_surf_votes"] = surf_votes
    
#     if not ms["sufficient"]:
#         r = (False, "Analyzing Face...")
#         sess["last_r"]=r
#         return r

#     dark_mode    = lighting in ("very_dark","dark","backlit")
#     lc_thr       = 0.10 if dark_mode else 0.12
#     has_depth    = any([geom["par"]>Config.PARALLAX_THR, geom["yaw"]>Config.YAW_THR,
#                         geom["fish"]>Config.FISHEYE_THR, geom["zoom"], geom["strong"]])

#     # ── IMMEDIATE HARD REJECTS ──────────────────────────────────────────────
#     ai_hist = list(sess.get("ai_h", []))
#     # FIX #7: Only use AI average if we have sufficient history
#     if len(ai_hist) >= 2:
#         avg_ai = float(np.mean(ai_hist[-2:]))
#     else:
#         avg_ai = 1.0

#     # if len(ai_hist) >= 2 and avg_ai < 0.20:
#     #     r = (False, f"❌ Spoof Detected by AI ({avg_ai:.2f})")
#     #     sess["last_r"] = r
#     #     return r

#     # if sr["is_screen"] or sr.get("score", 0) > 45:
#     #     r = (False, "❌ Spoof Screen Detected")
#     #     sess["last_r"] = r
#     #     return r
        
#     # if rr["is_replay"] or rr.get("score", 0) > 45:
#     #     r = (False, "❌ Spoof Video Replay Detected")
#     #     sess["last_r"] = r
#     #     return r

#     is_mobile = sess.get("device") == "mobile"

#     ai_thr = 0.15 if is_mobile else 0.20

#     if len(ai_hist) >= 2 and avg_ai < ai_thr:
#         return False, f"❌ Spoof Detected by AI ({avg_ai:.2f})"


#     if sr["is_screen"] or sr.get("score", 0) > (55 if is_mobile else 45):
#         return (False, "❌ Spoof Screen Detected")
       

#     if rr["is_replay"] or rr.get("score", 0) > (60 if is_mobile else 45):
#         return (False, "❌ Spoof Video Replay Detected")


#     if (linr["linear"] or surf_votes >= 2) and not sess["last_parallax"] and avg_ai < 0.85:
#         r = (False, "❌ Spoof Printed Media (2D Plane)")
#         sess["last_r"] = r
#         return r
#     # ────────────────────────────────────────────────────────────────────────

#     has_live = (
#         blink_r["count"] >= 1         or
#         micro_r["consistency"] >= lc_thr or
#         micro_r["raw_dets"] >= 1      or
#         bio_mot
#     )

#     if surf_votes >= 2 or linr["linear"] or sr["is_screen"] or rr["is_replay"] or avg_ai < 0.60:
#         has_live = False
#         bio_mot = False
#         blink_seen = False
#         micro_r["consistency"] = 0.0
#         micro_r["raw_dets"] = 0

#     low_light = bool(ls.get("is_backlit") or lighting in ("very_dark","dark"))
#     raw_photo = bool(pr.get("is_photo",False))
#     sess["raw_ps"] = (sess.get("raw_ps",0)+1) if raw_photo else 0

#     if low_light:
#         sp_photo = (pr.get("score",0)>=78 and pr.get("indicator_count",0)>=3
#                     and pr.get("confidence",0)>=0.50 and not has_live
#                     and (sr.get("is_screen") or rr.get("is_replay") or surf_votes>=3))
#     else:
#         sp_photo = (pr.get("score",0)>=92 and pr.get("indicator_count",0)>=4
#                     and pr.get("confidence",0)>=0.62)

#     corroborated = (sr.get("is_screen") or rr.get("is_replay") or surf_votes >= (2 if low_light else 3))
#     confirmed_photo = sp_photo or (sess.get("raw_ps",0)>=2 and corroborated and not has_live)


#     is_mobile = sess.get("device") == "mobile"

#     if confirmed_photo and not has_live:
#         sess["photo_warning"] = True



#     # if confirmed_photo and not has_live:
#     #     r = (False, "❌ Spoof Printed Photo Detected")
#     #     sess["last_r"] = r
#     #     return r

#     if confirmed_photo and not has_live:
#         return False, "❌ Spoof Printed Photo Detected"
#     # if is_mobile and pr.get("score", 0) < 110:
#         # pass # allow (false positive case)

#     # else:
#         # return False, "❌ Spoof Printed Photo Detected"



#     mc_con     = micro_r["consistency"]
#     has_con_mc = mc_con >= Config.MICRO_CONSISTENCY
#     has_any_mc = micro_r["raw_dets"]>0 or mc_con>0.12
#     blink_seen = blink_r["count"] >= 1

#     ai_highly_confident = sess.get("last_ai", 1.0) > 0.88
    
#     if surf_votes >= 1 or linr["linear"]:
#         ai_highly_confident = False

#     live_anchor = (
#         blink_seen          or
#         bio_mot             or
#         has_con_mc          or
#         has_depth           or
#         ai_highly_confident
#     )

#     if sess.get("device") == "mobile":
#         if has_con_mc or bio_mot:
#             live_anchor = True

#     live_cues = sum([1 if blink_seen else 0, 
#                      1 if has_depth else 0, 
#                      1 if has_con_mc else 0, 
#                      1 if bio_mot else 0,
#                      1 if ai_highly_confident else 0])

#     def _feat():
#         f = []
#         if linr["is_3d"]:              f.append("3D")
#         if ai_highly_confident:        f.append("Live")
#         elif has_con_mc or has_any_mc: f.append(f"Live({int(mc_con*100)}%)")
#         if has_depth:                  f.append("Depth")
#         if bio_mot:                    f.append("Bio")
#         return "+".join(f) if f else "Verified"

#     sig = {
#         "bio":        bio_mot,
#         "con_micro":  has_con_mc,
#         "depth":      has_depth,
#         "rotation":   geom["rot"],
#         "parallax":   geom["par"] > Config.PARALLAX_THR,
#         "any_3d":     has_depth or geom["par"]>Config.PARALLAX_THR,
#         "blink":      blink_seen,
#         "strong_yaw": geom["yaw"] > 0.10,
#         "strong_3d":  geom["strong"],
#         "any_micro":  has_any_mc,
#         "ai_bonus":   ai_highly_confident,
#         "no_photo":   not confirmed_photo,
#         "no_screen":  not sr["is_screen"],
#         "no_replay":  not rr["is_replay"],
#         # "photo":      confirmed_photo,
#         "photo":      confirmed_photo and not sess.get("photo_warning", False),
#         "screen":     sr["is_screen"],
#         "replay":     rr["is_replay"],
#         "linear":     linr["linear"],
#         "no_depth":   not has_depth,
#         "static":     not (ms["has_motion"] or micro_r["consistency"]>0.12 or bio_mot),
#         "rigid":      rigid_a,
#         "planar":     plan_a,
#         "tex_st":     tex_a,
#         "trans":      tran_a,
#     }
#     scorer = LivenessScorer()
#     res    = scorer.score(sig)

#     # ── OCCLUSION & JUNK EMBEDDING PREVENTION ───────────────────────────────
#     eyes_closed = physics["ear_left"] < 0.14 and physics["ear_right"] < 0.14
#     face_occluded = physics["asymmetry"] > 0.38
    
#     if eyes_closed:
#         r = (False, "👀 Please open your eyes clearly")
#         sess["last_r"] = r
#         return r
        
#     if face_occluded:
#         r = (False, "✋ Face occluded - Please look straight")
#         sess["last_r"] = r
#         return r
#     # ────────────────────────────────────────────────────────────────────────

#     # ── EARLY ACCEPT ─────────────────────────────────────────────────────────
#     # FIX #7: Require minimum AI history samples before early accept
#     if (elapsed >= 1.0 and res["score"] >= Config.EARLY_ACCEPT_SCORE and
#         len(ai_hist) >= Config.AI_MIN_SAMPLES_EARLY_ACCEPT):
#         if live_anchor:
#             if live_cues < Config.MIN_LIVE_CUES:
#                 r=(False,"Almost there...")
#                 sess["last_r"]=r
#                 return r
            
#             _risk = _compute_spoof_risk(sess)
#             sess["spoof_risk_level"] = _risk
#             _strong_live = (sess.get("last_ai", 1.0) >= 0.85)
            
#             if _risk >= 3 and not _strong_live:
#                 sess["force_new_id"] = True
#             else:
#                 sess["force_new_id"] = False
                
#             r=(True, f"✅ {_feat()} [{res['score']}]")
#             sess["last_r"]=r
#             return r

#     # ── ACCEPT ───────────────────────────────────────────────────────────────
#     if res["decision"] == "ACCEPT":
#         if elapsed < Config.MIN_VERIFY_TIME:
#             r=(False,"Scanning...")
#             sess["last_r"]=r
#             return r
#         if not live_anchor:
#             r=(False,"Processing...")
#             sess["last_r"]=r
#             return r
#         if live_cues < Config.MIN_LIVE_CUES:
#             r=(False,"Almost there...")
#             sess["last_r"]=r
#             return r
            
#         _risk = _compute_spoof_risk(sess)
#         sess["spoof_risk_level"] = _risk
#         _strong_live = (sess.get("last_ai", 1.0) >= 0.85)
        
#         if _risk >= 3 and not _strong_live:
#             sess["force_new_id"] = True
#         else:
#             sess["force_new_id"] = False
            
#         r=(True, f"✅ {_feat()} [{res['score']}]")
#         sess["last_r"]=r
#         return r
    
#     # ── REJECT ────────────────────────────────────────────────────────────────
#     if res["decision"] == "REJECT":
#         if not res["live_ev"] and linr["linear"]:
#             return (False,"❌ 2D image detected")
#         if elapsed > Config.MAX_VERIFY_TIME:
#             return (False,"Verification timeout")
#         r=(False,f"Analyzing... [{res['score']}]")
#         sess["last_r"]=r
#         return r

#     # ── REVIEW ────────────────────────────────────────────────────────────────
#     parts = []
#     if linr["is_3d"]:    parts.append("3D✅")
#     if ai_highly_confident: parts.append("Live✅")
#     if has_depth:         parts.append("Depth✅")
#     if parts:
#         r=(False, f"{' '.join(parts)} [{res['score']}]")
#     else:
#         r=(False, "Analyzing Face...")
#     sess["last_r"]=r
#     return r

# def get_performance_stats(sess):
#     if "liveness_start" not in sess: return {}
#     el = time.time() - sess["liveness_start"]
#     fc = sess.get("frame_cnt",0); pc = sess.get("proc_cnt",0)
#     return {"hardware_mode": HARDWARE_MODE, "elapsed_time": el,
#             "total_frames": fc, "processed_frames": pc,
#             "fps": fc/el if el>0 else 0,
#             "processing_fps": pc/el if el>0 else 0,
#             "skip_ratio": 1-(pc/max(fc,1)),
#             "frame_skip": Config.FRAME_SKIP,
#             "worker_threads": WORKER_THREADS}






# this is last attempt that am trying to implement face project 



# import cv2
# import numpy as np
# import time
# import mediapipe as mp
# import threading
# from collections import deque
# from concurrent.futures import ThreadPoolExecutor
# import multiprocessing
# import os
# import logging

# logger = logging.getLogger(__name__)

# import onnxruntime as ort

# # ══════════════════════════════════════════════════════════════════════════════
# # MiniFASNet  load
# # ══════════════════════════════════════════════════════════════════════════════
# _SPOOF_MODEL_PATH = "./models/MiniFASNetV2.onnx"

# try:
#     if os.path.exists(_SPOOF_MODEL_PATH):
#         _so = ort.SessionOptions()
#         _so.intra_op_num_threads   = 2
#         _so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
#         spoof_session     = ort.InferenceSession(
#             _SPOOF_MODEL_PATH, sess_options=_so,
#             providers=["CPUExecutionProvider"])
#         _SPOOF_INPUT_NAME = spoof_session.get_inputs()[0].name
#         logger.info("✅ MiniFASNet loaded")
#     else:
#         logger.warning("⚠️  MiniFASNet not found — AI vote disabled")
#         spoof_session     = None
#         _SPOOF_INPUT_NAME = None
# except Exception as _e:
#     logger.error(f"MiniFASNet load error: {_e}")
#     spoof_session     = None
#     _SPOOF_INPUT_NAME = None

# # ══════════════════════════════════════════════════════════════════════════════
# # Hardware
# # ══════════════════════════════════════════════════════════════════════════════
# def _hw():
#     n = multiprocessing.cpu_count()
#     try:
#         import torch
#         if torch.cuda.is_available() and n >= 4:
#             return "high_performance"
#     except Exception:
#         pass
#     return "desktop" if n >= 4 else "embedded"

# HARDWARE_MODE  = _hw()
# WORKER_THREADS = {"high_performance": 3, "desktop": 2, "embedded": 1}[HARDWARE_MODE]
# executor       = ThreadPoolExecutor(max_workers=WORKER_THREADS)

# # ══════════════════════════════════════════════════════════════════════════════
# # MediaPipe
# # ══════════════════════════════════════════════════════════════════════════════
# _mp_lock    = threading.Lock()
# face_detector = mp.solutions.face_detection.FaceDetection(
#     model_selection=0, min_detection_confidence=0.45)
# face_mesh     = mp.solutions.face_mesh.FaceMesh(
#     static_image_mode=False, max_num_faces=1,
#     refine_landmarks=False,
#     min_detection_confidence=0.45, min_tracking_confidence=0.45)

# # ══════════════════════════════════════════════════════════════════════════════
# # Config
# # ══════════════════════════════════════════════════════════════════════════════
# class Config:
#     MIN_FACE_SIZE       = 70
#     # MIN_FACE_SIZE       = 50
#     MIN_BRIGHTNESS      = 8

#     GLOBAL_TIMEOUT      = 15.0
#     MAX_VERIFY_TIME     = 10.0
#     MIN_VERIFY_TIME     = 0.5          
#     REQUIRED_FRAMES     = 6  # Kept at 6 to ensure 2D math arrays fill properly

#     MIN_MOTION_THR      = 0.0007       
#     MICRO_FRAMES_MIN    = 4
#     MICRO_CONSISTENCY   = 0.18         
#     MICRO_VAR_LO        = 0.00004
#     MICRO_VAR_HI        = 0.028

#     PARALLAX_THR        = 0.0018
#     YAW_THR             = 0.028
#     FISHEYE_THR         = 0.0010
#     ASYM_THR            = 0.006
#     STRONG_3D_THR       = 0.006

#     LINEARITY_CORR      = 0.997
#     LINEARITY_ERR_MAX   = 0.0002

#     PHOTO_SCORE_THR     = 58
#     SCREEN_SCORE_THR    = 55   
#     REPLAY_SCORE_THR    = 55   
    
#     PHOTO_MIN_IND       = 3
#     GLOSSY_CNT_THR      = 2
#     PRINTER_FREQ_THR    = 0.17
#     MOIRE_THR           = 0.15

#     ACCEPT_SCORE        = 55           
#     REVIEW_SCORE        = 35
#     EARLY_ACCEPT_SCORE  = 80           

#     AI_MIN_ELAPSED      = 4.0
#     AI_HIST_LEN         = 12
#     AI_AVG_THRESHOLD    = 0.05         
#     AI_MIN_HEURISTICS   = 2
    
#     # FIX #2, #6: Increased zoom thresholds to prevent false positives
#     # from normal user movements like leaning back or slight head tilts
#     ZOOM_SC_CHANGE      = 0.25  # was 0.18: increased from 18% to 25%
#     ZOOM_SC_CONSIST     = 0.78  # was 0.72: increased from 72% to 78%
#     ZOOM_YAW_SPAN       = 0.020  # was 0.035: decreased from 3.5° to 2.0° (stricter)
#     ZOOM_EYE_SPAN       = 0.012  # was 0.016: decreased from 1.6% to 1.2%
#     ZOOM_FISH_SPAN      = 0.005  # was 0.007: decreased from 0.7% to 0.5%

#     EXTREME_DARK_FRAMES = 3
#     NO_FACE_FRAMES      = 45

#     MIN_LIVE_CUES       = 1            

#     DIST_USER_THR           = 0.15
#     DIST_PHOTO_BAND_MIN     = 0.05
#     DIST_PHOTO_BAND_MAX     = 0.18
#     DIST_PHOTO_VOTES        = 2
#     DIST_PHONE_BAND_MIN     = 0.015
#     DIST_PHONE_BAND_MAX     = 0.060
#     DIST_PHONE_VOTES        = 2

#     SIDE_DIFF_THR       = 52.0
#     BACKLIGHT_THR       = 24.0
#     MIN_LOCAL_CONTR     = 16.0
#     MIN_DYN_RANGE       = 24.0
#     OVEREXP_BRIGHT      = 228
#     OVEREXP_CONTR_MAX   = 28

#     # FRAME_SKIP          = 1
#     FRAME_SKIP          = 2

#     ENABLE_CACHE        = True
#     # SPOOF_EVERY_N       = 2
#     SPOOF_EVERY_N       = 3
    
#     # FIX #7: Minimum AI history for reliable averaging (prevent single-frame glitches)
#     AI_MIN_SAMPLES_EARLY_ACCEPT = 3  # Require at least 3 AI samples before early accept


# def get_runtime_profile(sess):
#     """
#     Runtime tuning layer for different camera/network conditions.
#     This does not replace the core liveness/spoof/lighting logic; it only
#     adapts timing and frame-budget requirements for slower mobile/tablet flows.
#     """
#     device = str((sess or {}).get("portable_client", (sess or {}).get("device", "desktop"))).lower()
#     is_portable = device in ("mobile", "tablet")

#     return {
#         "global_timeout": 26.0 if is_portable else Config.GLOBAL_TIMEOUT,
#         "frame_skip": 1 if is_portable else Config.FRAME_SKIP,
#         "required_frames": 4 if is_portable else Config.REQUIRED_FRAMES,
#         "spoof_every_n": 2 if is_portable else Config.SPOOF_EVERY_N,
#     }

# # ══════════════════════════════════════════════════════════════════════════════
# # Face detection
# # ══════════════════════════════════════════════════════════════════════════════
# def detect_face(frame, sess=None):
#     if frame is None or frame.size == 0:
#         return None, None
#     if sess and Config.ENABLE_CACHE and "last_bbox" in sess:
#         if sess.get("frames_since_det", 99) < 3:
#             sess["frames_since_det"] += 1
#             x, y, bw, bh = sess["last_bbox"]
#             H, W, _ = frame.shape
#             if 0 <= x < W and 0 <= y < H and x+bw <= W and y+bh <= H:
#                 fc = frame[y:y+bh, x:x+bw]
#                 try:
#                     fc = cv2.resize(fc, (224, 224))
#                     return fc, {"bbox": (x,y,bw,bh),
#                                 "center": (x+bw//2, y+bh//2),
#                                 "size": max(bw,bh),
#                                 "face_ratio": (bw*bh)/(H*W)}
#                 except Exception:
#                     pass

#     rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
#     with _mp_lock:
#         res = face_detector.process(rgb)
#     if not res.detections:
#         if sess: sess["frames_since_det"] = 0
#         return None, None

#     bb = res.detections[0].location_data.relative_bounding_box
#     H, W, _ = frame.shape
#     x  = max(0, int(bb.xmin * W));    y  = max(0, int(bb.ymin * H))
#     bw = min(int(bb.width  * W), W-x); bh = min(int(bb.height * H), H-y)


    
#     # if bw < Config.MIN_FACE_SIZE or bh < Config.MIN_FACE_SIZE:
#     #     if sess: sess["frames_since_det"] = 0
#     #     return None, None

#     min_face = 70 

#     if sess and sess.get("device") == "mobile":
#         min_face = 45 if sess.get("far_face") else 60

#     if bw < min_face or bh < min_face:
#         if sess: sess["frames_since_det"] = 0
#         return None, None

#     if sess:
#         sess["last_bbox"]       = (x, y, bw, bh)
#         sess["frames_since_det"]= 0

#     fc = frame[y:y+bh, x:x+bw]
#     try:
#         # fc = cv2.resize(fc, (256, 256))
#         fc = cv2.resize(fc, (224, 224))
#     except Exception:
#         return None, None
#     return fc, {"bbox": (x,y,bw,bh), "center": (x+bw//2,y+bh//2),
#                 "size": max(bw,bh), "face_ratio": (bw*bh)/(H*W)}

# # ══════════════════════════════════════════════════════════════════════════════
# # Lighting
# # ══════════════════════════════════════════════════════════════════════════════
# def analyze_lighting(face, sess=None):
#     gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
#     H, W = gray.shape
#     br   = float(np.mean(gray))
#     co   = float(np.std(gray))
#     dy   = float(np.percentile(gray, 90) - np.percentile(gray, 10))
#     sd   = abs(float(np.mean(gray[:, :max(1,W//2)])) - float(np.mean(gray[:, max(1,W//2):])))
#     b    = max(8, min(H,W)//10)
#     ctr  = gray[b:H-b, b:W-b] if (H-2*b)>8 and (W-2*b)>8 else gray
#     bm   = np.ones_like(gray, dtype=np.uint8)
#     if ctr.shape != gray.shape: bm[b:H-b, b:W-b] = 0
#     bv   = gray[bm==1]
#     bdelta = float(np.mean(bv) if bv.size else br) - float(np.mean(ctr))
#     sr   = sd >= Config.SIDE_DIFF_THR  and co >= 12 and dy >= 18
#     br2  = bdelta >= Config.BACKLIGHT_THR and br < 145 and co >= 10
#     ov   = br >= Config.OVEREXP_BRIGHT and co <= Config.OVEREXP_CONTR_MAX
#     if sess is not None:
#         sess["side_s"] = (sess.get("side_s",0)+1) if sr  else 0
#         sess["back_s"] = (sess.get("back_s",0)+1) if br2 else 0
#         is_side = sess["side_s"] >= 2
#         is_back = sess["back_s"] >= 2
#     else:
#         is_side = sr; is_back = br2
#     if   ov:       cond = "overexposed"
#     elif is_back:  cond = "backlit"
#     elif is_side:  cond = "side_lit"
#     elif br < 40:  cond = "very_dark"
#     elif br < 80:  cond = "dark"
#     elif br < 160: cond = "normal"
#     elif br < 220: cond = "bright"
#     else:          cond = "very_bright"
#     if sess is not None:
#         sess["lighting_state"] = {"condition": cond, "brightness": br,
#                                   "contrast": co, "dynamic_range": dy,
#                                   "is_side_lit": is_side, "is_backlit": is_back,
#                                   "is_overexposed": ov, "border_delta": bdelta}
#     return cond

# def enhance_for_lighting(face, cond):
#     if cond in ("very_dark", "dark", "backlit"):
#         lab = cv2.cvtColor(face, cv2.COLOR_BGR2LAB)
#         l, a, b = cv2.split(lab)
#         clip = 3.2 if cond in ("very_dark","backlit") else 2.4
#         l    = cv2.createCLAHE(clipLimit=clip, tileGridSize=(8,8)).apply(l)
#         enh  = cv2.cvtColor(cv2.merge([l,a,b]), cv2.COLOR_LAB2BGR)
#         g    = 1.35 if cond in ("backlit","very_dark") else 1.20
#         lut  = np.array([((i/255)**(1/g))*255 for i in range(256)], dtype=np.uint8)
#         return cv2.LUT(enh, lut)
#     if cond in ("overexposed", "very_bright"):
#         g   = 0.85 if cond == "overexposed" else 0.90
#         lut = np.array([((i/255)**g)*255 for i in range(256)], dtype=np.uint8)
#         dk  = cv2.LUT(face, lut)
#         lab = cv2.cvtColor(dk, cv2.COLOR_BGR2LAB)
#         l, a, b = cv2.split(lab)
#         l   = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8,8)).apply(l)
#         return cv2.cvtColor(cv2.merge([l,a,b]), cv2.COLOR_LAB2BGR)
#     return face

# def check_face_quality(face, cond, sess=None):
#     gray  = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
#     br    = float(np.mean(gray))
#     co    = float(np.std(gray))
#     dy    = float(np.percentile(gray,90) - np.percentile(gray,10))
#     thr   = {"very_dark":0.7,"dark":0.8,"normal":1.2,"bright":1.3,
#              "very_bright":1.4,"overexposed":0.6,"side_lit":0.9,"backlit":0.7}
#     ms    = thr.get(cond, 1.2)
#     sh    = float(cv2.Laplacian(gray, cv2.CV_64F).var())
#     if sh < ms and cond in ("very_dark","dark","backlit","side_lit","overexposed"):
#         eq = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8)).apply(gray)
#         sh = max(sh, float(cv2.Laplacian(eq, cv2.CV_64F).var()))
#     if sh < ms:
#         return False, "Focus camera or clean lens"
#     if cond == "overexposed":
#         return True, "Good"
#     minb = Config.MIN_BRIGHTNESS
#     if cond in ("very_dark","dark","side_lit","backlit"):
#         if co >= Config.MIN_LOCAL_CONTR and dy >= Config.MIN_DYN_RANGE:
#             minb = 5
#     if br < minb:
#         return False, "Too dark"
#     return True, "Good"

# # ══════════════════════════════════════════════════════════════════════════════
# # Heuristic anti-spoof detectors
# # ══════════════════════════════════════════════════════════════════════════════
# def _detect_photo(face_crop, sess):

#     if sess.get("relax_spoof"):
#         return {"score" : 0, "is_photo": False, "reasons": []}


#     score = 0; reasons = []; cfs = []
#     gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
#     sess.setdefault("photo_dets", deque(maxlen=10))

#     _, br = cv2.threshold(gray, 228, 255, cv2.THRESH_BINARY)
#     cnts, _ = cv2.findContours(br, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#     gs = [cv2.contourArea(c) for c in cnts
#           if 15 < cv2.contourArea(c) < 1000 and cv2.arcLength(c,True) > 0 and
#           4*np.pi*cv2.contourArea(c)/(cv2.arcLength(c,True)**2) > 0.3]
#     if len(gs) >= Config.GLOSSY_CNT_THR:
#         score += 30; reasons.append("glossy"); cfs.append(0.8)

#     hch = cv2.cvtColor(face_crop, cv2.COLOR_BGR2HSV)[:,:,0]
#     mag = np.abs(np.fft.fftshift(np.fft.fft2(hch)))
#     r, c = hch.shape; cr, cc = r//2, c//2
#     mk  = np.zeros((r,c), dtype=np.uint8)
#     cv2.circle(mk,(cc,cr),75,1,-1); cv2.circle(mk,(cc,cr),6,0,-1)
#     pr  = float(np.sum(mag*mk))/(float(np.sum(mag))+1e-6)
    
#     # if pr > Config.PRINTER_FREQ_THR:
#     #     score += 40; reasons.append("printer"); cfs.append(0.85)

#     thr = Config.PRINTER_FREQ_THR

#     # Adjust for mobile cameras

#     if sess.get("device") == "mobile":
#         thr += 0.05 # increase tolerance for mobile cameras

#     if pr > thr:
#         score += 40; reasons.append("printer"); cfs.append(0.85)

    

#     lap = cv2.Laplacian(gray, cv2.CV_64F)
#     tv, tu = np.var(lap), np.std(lap)
#     if 35 < tv < 400 and 7 < tu < 28:
#         score += 25; reasons.append("paper_tex"); cfs.append(0.7)

#     edges = cv2.Canny(gray, 40, 140)
#     if "prev_edges" in sess:
#         ec = float(np.sum(cv2.absdiff(edges,sess["prev_edges"])>0)) / edges.size
#         # if ec < 0.035:  
#         #     score += 25; reasons.append("static_edges"); cfs.append(0.80)

#         thr_ec = 0.035

#         if sess.get("device") == "mobile":
#             thr_ec += 0.015 # increase tolerance for mobile cameras

#         if sess.get("far_face"):
#             thr_ec += 0.02

#         if ec < thr_ec:  
#             score += 25; reasons.append("static_edges"); cfs.append(0.80)    
#     sess["prev_edges"] = edges.copy()

#     hf = cv2.cvtColor(face_crop, cv2.COLOR_BGR2HSV)
#     if np.std(hf[:,:,0]) < 15 and np.std(hf[:,:,1]) < 20:
#         score += 20; reasons.append("flat_color"); cfs.append(0.6)

#     sess["photo_dets"].append({"s": score, "n": len(reasons)})
#     if len(sess["photo_dets"]) >= 5:
#         sc_arr = [d["s"] for d in sess["photo_dets"]]
#         if np.mean(sc_arr) > 45 and np.std(sc_arr) < 15:
#             score += 20; reasons.append("consistent"); cfs.append(0.9)

#     ac = float(np.mean(cfs)) if cfs else 0.0
#     is_photo = (
#         (score >= 100 and len(reasons) >= 4 and ac >= 0.82) or
#         (score > Config.PHOTO_SCORE_THR and len(reasons) >= Config.PHOTO_MIN_IND and ac > 0.55)
#     )

#     if sess.get("far_face"):
#         score *= 0.7

#     return {"score": score, "is_photo": is_photo, "reasons": reasons,
#             "indicator_count": len(reasons), "confidence": ac, "printer_ratio": pr}

# def _detect_screen(face_crop, sess):

#     if sess.get("relax_spoof"):
#         return {"score": 0, "is_photo": False, "reasons": []} 


#     score = 0; reasons = []
#     gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    
#     _, bright = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY)
#     bright_pixels = np.sum(bright > 0)
#     if bright_pixels > 800: 
#         score += 25; reasons.append("screen_glare")

#     mag   = np.abs(np.fft.fftshift(np.fft.fft2(gray)))
#     rows, cols = gray.shape; cr, cc = rows//2, cols//2
#     mh    = np.zeros((rows,cols), dtype=np.uint8)
#     cv2.circle(mh,(cc,cr),100,1,-1); cv2.circle(mh,(cc,cr),60,0,-1)
#     mr    = float(np.sum(mag*mh))/(float(np.sum(mag))+1e-6)
    
#     if mr > Config.MOIRE_THR:
#         score += 40; reasons.append("moire")
#     if score > 35:
#         ac = cv2.matchTemplate(gray, gray[1:,1:], cv2.TM_CCOEFF_NORMED)
#         if np.max(ac) > 0.98:
#             score += 30; reasons.append("pixel_grid")
            
#     if "prev_scr_br" in sess:
#         bd = abs(float(np.mean(gray)) - sess["prev_scr_br"])
#         if 2.0 < bd < 5.0:
#             sess["flicker"] = sess.get("flicker",0)+1
#             if sess["flicker"] > 8:
#                 score += 25; reasons.append("flicker")
                
#     rp = np.mean(gray.astype(np.float32), axis=1); rp -= np.mean(rp)
#     if rp.size > 8:
#         sp = np.abs(np.fft.rfft(rp))
#         if sp.size > 3:
#             hf = sp[3:]
#             if float(np.max(hf))/(float(np.mean(hf))+1e-6) > 3.8:
#                 score += 25; reasons.append("banding")
                
#     sess["prev_scr_br"] = float(np.mean(gray))
#     is_screen = score >= Config.SCREEN_SCORE_THR and len(reasons) >= 2
#     return {"score": score, "is_screen": is_screen, "reasons": reasons, "moire": mr}

# def _detect_replay(face_crop, sess):
#     score = 0; reasons = []
#     gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
#     bv = [np.var(gray[i:i+8,j:j+8]) for i in range(0,gray.shape[0]-8,8) for j in range(0,gray.shape[1]-8,8)]
#     if np.std(bv) < 60:
#         score += 30; reasons.append("compression")
#     if "prev_rep" in sess:
#         mm = float(np.mean(cv2.absdiff(gray, sess["prev_rep"])))
#         sess.setdefault("mot_h", deque(maxlen=10)).append(mm)
#         if len(sess["mot_h"]) >= 10:
#             if np.var(list(sess["mot_h"])) < 2.0:
#                 score += 35; reasons.append("smooth_motion")
#             ma = np.array(sess["mot_h"], dtype=np.float32) - np.mean(sess["mot_h"])
#             dn = float(np.sum(ma*ma))+1e-6
#             for lag in (2,3,4,5):
#                 if ma.size>lag and float(np.sum(ma[:-lag]*ma[lag:]))/dn > 0.82:
#                     score += 25; reasons.append("periodic"); break
#     sm   = cv2.resize(gray,(24,24),interpolation=cv2.INTER_AREA)
#     sig  = (sm > float(np.median(sm))).astype(np.uint8).flatten()
#     sess.setdefault("rep_sigs", deque(maxlen=30)).append(sig)
#     lh = False
#     if len(sess["rep_sigs"]) >= 14:
#         lh = min((float(np.mean(sig != sess["rep_sigs"][-1-lg]))
#                   for lg in (6,7,8,9,10,11,12) if len(sess["rep_sigs"])>lg),
#                  default=1.0) < 0.055
#     sess["loop_hits"] = (sess.get("loop_hits",0)+1) if lh else max(0,sess.get("loop_hits",0)-1)
#     if sess["loop_hits"] >= 2:
#         score += 45; reasons.append("loop")
#     if "prev_sig" in sess:
#         sess.setdefault("ham_h", deque(maxlen=12)).append(float(np.mean(sig!=sess["prev_sig"])))
#         if len(sess["ham_h"])>=8 and sum(1 for h in sess["ham_h"] if h<0.020)>=4:
#             score += 30; reasons.append("frame_repeat")
#     sess["prev_sig"] = sig; sess["prev_rep"] = gray.copy()
#     is_r = (("loop" in reasons and ("frame_repeat" in reasons or "periodic" in reasons)) or
#             (score>=85 and len(reasons)>=2) or
#             (score>=Config.REPLAY_SCORE_THR and len(reasons)>=2))
#     return {"score": score, "is_replay": is_r, "reasons": reasons}

# # ══════════════════════════════════════════════════════════════════════════════
# # Landmarks & physics
# # ══════════════════════════════════════════════════════════════════════════════
# def extract_landmarks_and_physics(face_crop, bbox_size):
#     rgb = cv2.cvtColor(face_crop, cv2.COLOR_BGR2RGB)
#     with _mp_lock:
#         res = face_mesh.process(rgb)
#     if not res.multi_face_landmarks:
#         return None
#     lm   = res.multi_face_landmarks[0].landmark
#     H, W = face_crop.shape[:2]
#     nt   = np.array([lm[1].x, lm[1].y])
#     lc   = np.array([lm[234].x, lm[234].y])
#     rc   = np.array([lm[454].x, lm[454].y])
#     fw   = np.linalg.norm(lc - rc)
#     nw   = np.linalg.norm(np.array([lm[49].x,lm[49].y]) - np.array([lm[279].x,lm[279].y]))

#     def _ear(idx):
#         v  = np.linalg.norm(np.array([lm[idx[1]].x*W,lm[idx[1]].y*H]) -
#                             np.array([lm[idx[5]].x*W,lm[idx[5]].y*H]))
#         he = np.linalg.norm(np.array([lm[idx[0]].x*W,lm[idx[0]].y*H]) -
#                             np.array([lm[idx[3]].x*W,lm[idx[3]].y*H]))
#         return v / (he + 1e-6)

#     el   = _ear([33,159,158,133,153,145])
#     er   = _ear([362,386,385,263,380,374])
#     lew  = np.linalg.norm(np.array([lm[33].x,lm[33].y]) - np.array([lm[133].x,lm[133].y]))
#     rew  = np.linalg.norm(np.array([lm[362].x,lm[362].y]) - np.array([lm[263].x,lm[263].y]))
#     asym = abs(np.linalg.norm(lc-nt)-np.linalg.norm(rc-nt)) / (fw+1e-6)
#     yaw  = (nt[0] - (lc[0]+rc[0])/2) / (fw+1e-6)

#     return {"nose": nt, "face_width": fw, "fisheye_ratio": nw/(fw+1e-6),
#             "eye_ratio": lew/(rew+1e-6), "ear_left": el, "ear_right": er,
#             "asymmetry": asym, "bbox_size": bbox_size, "yaw_estimate": yaw,
#             "all_landmarks": lm}

# def detect_blinks(sess, ear_l, ear_r):
#     """
#     FIX #2: Blink state is now properly initialized in app.py reset_session_data(),
#     so this function won't suffer from persistent state across sessions.
#     """
#     sess.setdefault("blink_state", "open")
#     sess.setdefault("blink_cnt",   0)
#     sess.setdefault("blink_frm",   0)
#     ear = (ear_l + ear_r) / 2.0
#     if sess["blink_state"] == "open":
#         if ear < 0.18: sess["blink_state"]="closing"; sess["blink_frm"]=1
#     else:
#         sess["blink_frm"] += 1
#         if ear >= 0.18:
#             if 1 <= sess["blink_frm"] <= 10: sess["blink_cnt"] += 1
#             sess["blink_state"]="open"; sess["blink_frm"]=0
#     return {"count": sess["blink_cnt"]}

# def detect_micro_movements(sess, physics):
#     sess.setdefault("micro_h",  deque(maxlen=20))
#     sess.setdefault("micro_d",  deque(maxlen=15))
#     lm = physics.get("all_landmarks")
#     if not lm:
#         return {"has_micro": False, "consistency": 0.0, "raw_dets": 0}
#     nt = physics["nose"]
#     le = np.array([(lm[33].x+lm[133].x)/2, (lm[33].y+lm[133].y)/2])
#     re = np.array([(lm[362].x+lm[263].x)/2,(lm[362].y+lm[263].y)/2])
#     mc = np.array([(lm[61].x+lm[291].x)/2, (lm[61].y+lm[291].y)/2])
#     sess["micro_h"].append({"n":nt,"le":le,"re":re,"m":mc})
#     if len(sess["micro_h"]) < Config.MICRO_FRAMES_MIN:
#         return {"has_micro": False, "consistency": 0.0, "raw_dets": 0}
#     N  = np.array([h["n"]  for h in sess["micro_h"]])
#     LE = np.array([h["le"] for h in sess["micro_h"]])
#     RE = np.array([h["re"] for h in sess["micro_h"]])
#     M  = np.array([h["m"]  for h in sess["micro_h"]])
#     dets = []
#     if Config.MICRO_VAR_LO < np.var(np.diff(N[:,1])) < 0.026:
#         dets.append("breath")
#     all_p = np.concatenate([N,LE,RE,M])
#     mv = np.var(np.diff(all_p, axis=0))
#     if Config.MICRO_VAR_LO < mv < Config.MICRO_VAR_HI:
#         dets.append("tremor")
#     ec = (LE+RE)/2.0
#     if len(ec)>3 and np.sum(np.linalg.norm(np.diff(ec,axis=0),axis=1)>0.0003)>=1:
#         dets.append("saccade")
#     fc_pt = (N+M)/2.0
#     if 0.00003 < np.var(np.diff(fc_pt,axis=0)) < 0.016:
#         dets.append("nat_var")
#     ov = np.var(np.diff(N,axis=0))
#     ms2= np.linalg.norm(np.mean(np.diff(N,axis=0),axis=0))
#     if 0.00008 < ov < 0.015 and ms2 > 0.00008:
#         dets.append("movement")
#     sess["micro_d"].append(bool(dets))
#     cons = (float(np.mean(list(sess["micro_d"])))
#             if len(sess["micro_d"]) >= Config.MICRO_FRAMES_MIN else 0.0)
#     return {"has_micro": cons >= Config.MICRO_CONSISTENCY and bool(dets),
#             "consistency": cons, "raw_dets": len(dets)}

# def detect_biological_motion(sess, physics):
#     sess.setdefault("bio_h", deque(maxlen=12))
#     sess["bio_h"].append(physics["nose"])
#     if len(sess["bio_h"]) < 4:
#         return False
#     pts = np.array(sess["bio_h"])
#     vel = np.linalg.norm(np.diff(pts,axis=0),axis=1)
#     acc = np.diff(vel)
#     return float(np.std(vel)) > 0.00020 and float(np.std(acc)) > 0.00012

# def analyze_motion_state(sess, physics):
#     sess.setdefault("phys_h",  deque(maxlen=15))
#     sess.setdefault("tot_d",   0.0)
#     sess.setdefault("mot_det", False)
#     sess["phys_h"].append(physics)
#     runtime = get_runtime_profile(sess)
#     required_frames = int(runtime["required_frames"])
#     if len(sess["phys_h"]) > 1:
#         d = np.linalg.norm(physics["nose"] - sess["phys_h"][-2]["nose"])
#         sess["tot_d"] += d
#         if d > Config.MIN_MOTION_THR: sess["mot_det"] = True
#     # OLD:
#     # if len(sess["phys_h"]) < Config.REQUIRED_FRAMES:
#     if len(sess["phys_h"]) < required_frames:
#         return {"has_motion": sess["mot_det"], "sufficient": False, "disp": sess["tot_d"]}
#     s = sess["phys_h"][0]; e = sess["phys_h"][-1]
#     nm = np.linalg.norm(e["nose"]-s["nose"])
#     return {"has_motion": nm>Config.MIN_MOTION_THR or sess["mot_det"],
#             "sufficient": True, "disp": nm, "start": s, "end": e}

# def detect_3d_geometry(sess, ms, is_dist):
#     empty = {"rot": False, "zoom": False, "yaw": 0.0, "par": 0.0,
#              "fish": 0.0, "strong": False}
#     if not ms["sufficient"]: return empty
#     s = ms["start"]; e = ms["end"]
#     par  = abs(e["eye_ratio"] - s["eye_ratio"])
#     rot  = par >= Config.PARALLAX_THR
#     yaw  = abs(e["yaw_estimate"] - s["yaw_estimate"])
#     if yaw >= Config.YAW_THR: rot = True
#     adelta = max(abs(h["asymmetry"]-s["asymmetry"]) for h in sess["phys_h"])
#     if adelta >= Config.ASYM_THR: rot = True
#     fish = abs(e["fisheye_ratio"] - s["fisheye_ratio"])
#     zoom = fish >= Config.FISHEYE_THR or (is_dist and fish >= Config.FISHEYE_THR*0.6)
#     strong = (par > Config.STRONG_3D_THR or yaw > Config.YAW_THR*1.5
#               or fish > Config.FISHEYE_THR*2)
#     return {"rot": rot, "zoom": zoom, "yaw": yaw, "par": par, "fish": fish, "strong": strong}

# def detect_linearity(sess, ms):
#     e = {"linear": False, "is_3d": False, "corr": 0.0, "err": 0.0}
#     if not ms["sufficient"]: return e
#     hist = list(sess["phys_h"])
#     fws  = [h["face_width"] for h in hist]
#     nws  = [np.linalg.norm(np.array([h["all_landmarks"][49].x, h["all_landmarks"][49].y]) -
#                            np.array([h["all_landmarks"][279].x,h["all_landmarks"][279].y]))
#             for h in hist]
#     if len(fws) < max(5, Config.REQUIRED_FRAMES-1): return e
#     fw = np.array(fws); nw = np.array(nws)
#     sl, ic = np.polyfit(fw, nw, 1)
#     err    = float(np.std(nw - (sl*fw+ic)))
#     corr   = float(np.corrcoef(fw,nw)[0,1])
#     return {"linear": corr>Config.LINEARITY_CORR and err<Config.LINEARITY_ERR_MAX,
#             "is_3d": err>0.0006, "corr": corr, "err": err}

# def _rigid(sess, p):
#     sess.setdefault("rig_h", deque(maxlen=8))
#     lm = p["all_landmarks"]
#     le = np.array([lm[33].x,lm[33].y]); re = np.array([lm[263].x,lm[263].y])
#     ns = np.array([lm[1].x,lm[1].y]);   mo = np.array([lm[13].x,lm[13].y])
#     ed = np.linalg.norm(le-re)
#     sess["rig_h"].append((np.linalg.norm(ns-le)/(ed+1e-6),
#                           np.linalg.norm(mo-ns)/(ed+1e-6)))
#     if len(sess["rig_h"]) < 6: return False
#     return np.var(np.array(sess["rig_h"]),axis=0).mean() < 0.00002

# def _affine(sess, p):
#     lm  = p["all_landmarks"]
#     idx = [33,263,1,61,291,199,234,454]
#     cur = np.array([[lm[i].x,lm[i].y] for i in idx], dtype=np.float32)
#     if "aff_pr" not in sess:
#         sess["aff_pr"] = cur; sess.setdefault("aff_h", deque(maxlen=8)); return False
#     pr = sess["aff_pr"]; sess["aff_pr"] = cur
#     M, _ = cv2.estimateAffinePartial2D(pr, cur, method=cv2.LMEDS)
#     if M is None: sess["aff_h"].append(False); return False
#     pred = cv2.transform(pr[None,:,:], M)[0]
#     ok   = (float(np.mean(np.linalg.norm(cur-pr,axis=1)))>0.004 and
#             float(np.mean(np.linalg.norm(pred-cur,axis=1)))<0.0015)
#     sess["aff_h"].append(ok)
#     return float(np.mean(sess["aff_h"])) >= 0.70 if len(sess["aff_h"])>=5 else False

# def _planar(sess, p):
#     sess.setdefault("pln_h", deque(maxlen=6))
#     lm = p["all_landmarks"]
#     ns = np.array([lm[1].x,lm[1].y]); le = np.array([lm[234].x,lm[234].y]); re = np.array([lm[454].x,lm[454].y])
#     fw = np.linalg.norm(le-re)
#     sess["pln_h"].append(np.linalg.norm(ns-(le+re)/2)/(fw+1e-6))
#     return np.std(np.array(sess["pln_h"]))<0.0015 if len(sess["pln_h"])>=5 else False

# def _translation(sess, p):
#     sess.setdefault("trn_h", deque(maxlen=6))
#     lm = p["all_landmarks"]
#     ns = np.array([lm[1].x,lm[1].y])
#     sess["trn_h"].append([np.linalg.norm(np.array([lm[33].x,lm[33].y])-ns),
#                           np.linalg.norm(np.array([lm[263].x,lm[263].y])-ns),
#                           np.linalg.norm(np.array([lm[152].x,lm[152].y])-ns)])
#     if len(sess["trn_h"]) < 5: return False
#     h = np.array(sess["trn_h"]); n = h/(h.mean(axis=1,keepdims=True)+1e-6)
#     return np.var(n) < 0.0005

# def _zoom_photo(sess, p, meta):
#     """
#     FIX #2, #6: Adjusted zoom detection thresholds to prevent false positives
#     from normal user movements like leaning back or slight head tilts.
#     New thresholds:
#     - ZOOM_SC_CHANGE: 0.25 (was 0.18) - require 25% face size change
#     - ZOOM_SC_CONSIST: 0.78 (was 0.72) - require 78% monotonic direction
#     - ZOOM_YAW_SPAN: 0.020 (was 0.035) - stricter yaw span
#     - ZOOM_EYE_SPAN: 0.012 (was 0.016) - stricter eye ratio change
#     - ZOOM_FISH_SPAN: 0.005 (was 0.007) - stricter fisheye change
#     """
#     sess.setdefault("zm_h", deque(maxlen=8))
#     sess["zm_h"].append({"fr": float(meta.get("face_ratio",0)),
#                          "y":  float(p.get("yaw_estimate",0)),
#                          "e":  float(p.get("eye_ratio",0)),
#                          "f":  float(p.get("fisheye_ratio",0))})
#     if len(sess["zm_h"]) < 6: return False
#     h = list(sess["zm_h"])
#     R = np.array([x["fr"] for x in h], dtype=np.float32)
#     Y = np.array([x["y"]  for x in h], dtype=np.float32)
#     E = np.array([x["e"]  for x in h], dtype=np.float32)
#     F = np.array([x["f"]  for x in h], dtype=np.float32)
#     rsc = abs(R[-1]-R[0])/max(R[0],1e-6)
#     d = np.diff(R); nz = d[np.abs(d)>1e-5]
#     if nz.size < 4: return False
#     sc = max(float(np.mean(nz>0)), float(np.mean(nz<0)))
#     return (rsc>Config.ZOOM_SC_CHANGE and sc>Config.ZOOM_SC_CONSIST and
#             float(np.max(Y)-np.min(Y))<Config.ZOOM_YAW_SPAN and
#             float(np.max(E)-np.min(E))<Config.ZOOM_EYE_SPAN and
#             float(np.max(F)-np.min(F))<Config.ZOOM_FISH_SPAN)

# def _tex_static(sess, face_crop):
#     gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
#     sess.setdefault("tex_h", deque(maxlen=6))
#     sess["tex_h"].append(float(np.mean(np.abs(cv2.Laplacian(gray,cv2.CV_64F)))))
#     return np.std(np.array(sess["tex_h"])) < 0.15 if len(sess["tex_h"])>=5 else False


# def detect_camera_profile(face):
#     gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)

#     brightness = np.mean(gray)
#     sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()

#     if brightness < 60:
#         return "low_light"
#     elif brightness > 200:
#         return "overexposed"
#     elif sharpness < 50:
#         return "low_quality"
#     elif sharpness > 300:
#         return "over_sharp"
#     else:
#         return "normal"
    

# # ══════════════════════════════════════════════════════════════════════════════
# # MiniFASNet 
# # ══════════════════════════════════════════════════════════════════════════════
# def check_spoof_onnx(original_frame, bbox):
#     """
#     FIX #7: Added proper coordinate validation and fallback handling.
#     If original_frame has different dimensions than expected, validate bbox
#     coordinates are correct. If bbox is out of bounds for the frame, return
#     live probability 1.0 (conservative) and log the error.
#     """
#     if spoof_session is None or original_frame is None or original_frame.size == 0:
#         return 1.0
    
#     try:
#         x, y, bw, bh = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
#         H, W = original_frame.shape[:2]
        
#         # FIX #7: Validate bbox is in original frame coordinate space
#         if not (0 <= x < W and 0 <= y < H):
#             logger.warning(
#                 f"Spoof check bbox out of bounds: bbox=({x},{y},{bw},{bh}) "
#                 f"but frame is {W}x{H}. Returning conservative live_prob=1.0"
#             )
#             return 1.0
        
#         cx = x + bw//2; cy = y + bh//2
#         nw = int(bw * 2.2); nh = int(bh * 2.2)
#         x1 = cx - nw//2; y1 = cy - nh//2; x2 = x1 + nw; y2 = y1 + nh
        
#         # Validate cropping boundaries
#         if not (0 <= x1 < W and 0 <= y1 < H and x2 > 0 and y2 > 0):
#             logger.warning(f"Spoof check crop out of bounds, returning live_prob=1.0")
#             return 1.0
        
#         # Apply safe padding
#         pl = max(0, -x1)
#         pt = max(0, -y1)
#         pr2 = max(0, x2 - W)
#         pb = max(0, y2 - H)
        
#         crop = original_frame[max(0,y1):min(H,y2), max(0,x1):min(W,x2)]
#         if crop.size == 0:
#             logger.debug(f"Spoof check crop empty, returning live_prob=1.0")
#             return 1.0
        
#         if pl or pt or pr2 or pb:
#             crop = cv2.copyMakeBorder(crop, pt, pb, pl, pr2, cv2.BORDER_REPLICATE)
        
#         img = cv2.resize(crop, (80, 80), interpolation=cv2.INTER_LINEAR)
#         img = img.astype(np.float32)
#         img = np.ascontiguousarray(img.transpose(2, 0, 1))[np.newaxis]
        
#         out = spoof_session.run(None, {_SPOOF_INPUT_NAME: img})[0][0]
#         e = np.exp(out - out.max())
#         p = e / e.sum()
        
#         live_prob = float(p[1]) if len(p) > 1 else 1.0
#         return live_prob
        
#     except Exception as err:
#         logger.warning(f"Spoof ONNX error: {err}, returning conservative 1.0")
#         return 1.0

# # ══════════════════════════════════════════════════════════════════════════════
# # ArcFace eye alignment
# # ══════════════════════════════════════════════════════════════════════════════
# def align_face_for_arcface(original_frame, left_eye, right_eye, output_size=112):
#     """
#     FIX #8: Removed unused parameter. This function aligns a face for ArcFace
#     based on eye positions in the original frame coordinate system.
#     """
#     try:
#         lx, ly = float(left_eye[0]), float(left_eye[1])
#         rx, ry = float(right_eye[0]), float(right_eye[1])
        
#         dx = rx - lx
#         dy = ry - ly
#         angle = float(np.degrees(np.arctan2(dy, dx)))
        
#         ecx = (lx + rx) * 0.5
#         ecy = (ly + ry) * 0.5
#         H, W = original_frame.shape[:2]
        
#         M = cv2.getRotationMatrix2D((ecx, ecy), angle, 1.0)
        
#         rot = cv2.warpAffine(original_frame, M, (W, H),
#                              flags=cv2.INTER_LINEAR,
#                              borderMode=cv2.BORDER_REPLICATE)
        
#         ed = float(np.hypot(dx, dy))
#         cs = max(int(ed * 3.4), output_size)
#         cx = int(ecx)
#         cy = int(ecy + ed * 0.30)
#         half = cs // 2
#         x1 = cx - half
#         y1 = cy - half
#         x2 = cx + half
#         y2 = cy + half
        
#         pl = max(0, -x1)
#         pt = max(0, -y1)
#         pr2 = max(0, x2 - W)
#         pb = max(0, y2 - H)
#         crop = rot[max(0, y1):min(H, y2), max(0, x1):min(W, x2)]
        
#         if crop.size == 0:
#             return None
        
#         if pl or pt or pr2 or pb:
#             crop = cv2.copyMakeBorder(crop, pt, pb, pl, pr2, cv2.BORDER_REPLICATE)
        
#         return cv2.resize(crop, (output_size, output_size), interpolation=cv2.INTER_LINEAR)
#     except Exception as e:
#         logger.error(f"Alignment crashed: {e}")
#         return None

# # ══════════════════════════════════════════════════════════════════════════════
# # Liveness scorer
# # ══════════════════════════════════════════════════════════════════════════════
# class LivenessScorer:
#     W = {
#         "bio":       35, "con_micro": 30, "depth":     25,
#         "rotation":  20, "parallax":  15, "any_3d":    15,
#         "blink":     10, "strong_yaw":10, "strong_3d": 25,
#         "any_micro": 15, "ai_bonus":  40, 
#         "no_photo":  15, "no_screen":  5, "no_replay":  5,
#         "photo":   -150, "screen":   -30, "replay":   -30,
#         "linear":   -60, "no_depth": -20, "static":   -25,
#         "rigid":   -120, "planar":  -140, "tex_st":  -130,
#         "trans":   -160,
#     }

#     def score(self, sig):
#         total = sum(self.W[k] for k,v in sig.items() if v and k in self.W)
#         total = max(0, min(100, total))
#         live_ev = any([sig.get("bio"), sig.get("con_micro"), sig.get("depth"),
#                        sig.get("rotation"), sig.get("strong_3d"), sig.get("any_micro"), sig.get("ai_bonus")])
#         photo = sig.get("photo", False)
        
#         is_static = (sig.get("static") and not sig.get("con_micro")
#                      and not sig.get("any_micro") and not sig.get("bio"))
                     
#         if photo:
#             dec = "REJECT"; total = 0
#         elif is_static and not live_ev:
#             dec = "REJECT"; total = min(total, 20)
#         elif not live_ev and total < 20:
#             dec = "REJECT"
#         elif total >= Config.ACCEPT_SCORE and live_ev:
#             dec = "ACCEPT"
#         elif total >= Config.REVIEW_SCORE:
#             dec = "REVIEW"
#         else:
#             dec = "REJECT"
#         return {"score": total, "decision": dec, "live_ev": live_ev}

# def _compute_spoof_risk(sess):
#     """
#     Returns 0-3. Catches AI doubt, heuristics, and perfectly flat surfaces.
    
#     FIX #7: Improved AI history averaging. Now requires minimum samples
#     before trusting the AI average, preventing single-frame glitches.
#     """
#     risk = 0

#     ai_hist = list(sess.get("ai_h", []))
    
#     # FIX #7: Require minimum AI history before using it for risk assessment
#     if len(ai_hist) >= 2:
#         avg_ai = float(np.mean(ai_hist[-4:]))
#     else:
#         avg_ai = 1.0  # Conservative default if insufficient history

#     # Strict AI gate to protect against false spoof accusations
#     if avg_ai < 0.20:
#         risk += 3
#     elif avg_ai < 0.50:
#         risk += 2
#     elif avg_ai < 0.70:
#         risk += 1

#     pr = sess.get("last_pr", {})
#     sr = sess.get("last_sr", {})
#     rr = sess.get("last_rr", {})

#     if pr.get("is_photo"):
#         risk += 3
#     if sr.get("is_screen"):
#         risk += 2
#     if rr.get("is_replay"):
#         risk += 2

#     # --- THE PRINTED IMAGE DETECTOR ---
#     surf_votes = sess.get("_spoof_surf_votes", 0)
#     has_parallax = sess.get("last_parallax", True)
    
#     if surf_votes >= 2 and not has_parallax:
#         risk += 3  # It's a flat object!
#     # ----------------------------------

#     return min(risk, 3)

# # ══════════════════════════════════════════════════════════════════════════════
# # MAIN LIVENESS PIPELINE
# # ══════════════════════════════════════════════════════════════════════════════
# def check_liveness_production(face_crop, bbox_metadata, sess, original_frame=None):
#     """
#     Main liveness check pipeline. Returns (is_live, status_message).
    
#     Fixes applied:
#     - FIX #2: Zoom thresholds increased to prevent false positives
#     - FIX #3: ai_h properly initialized in reset_session_data()
#     - FIX #6: Proper bbox coordinate validation
#     - FIX #7: Minimum AI samples before early accept
#     """
#     if sess.get("liveness_start") is None:
#         sess["liveness_start"] = time.time()
#         sess["frame_cnt"]  = 0
#         sess["proc_cnt"]   = 0
#         return False, "Initializing..."

#     sess["frame_cnt"] = sess.get("frame_cnt",0) + 1
#     elapsed = time.time() - sess["liveness_start"]
#     runtime = get_runtime_profile(sess)

#     # OLD:
#     # if elapsed > Config.GLOBAL_TIMEOUT:
#     if elapsed > float(runtime["global_timeout"]):
#         return False, "Timeout - Try Again"

#     effective_frame_skip = max(1, int(runtime["frame_skip"]))

#     # OLD:
#     # if Config.FRAME_SKIP > 1 and sess["frame_cnt"] % Config.FRAME_SKIP != 0:
#     if effective_frame_skip > 1 and sess["frame_cnt"] % effective_frame_skip != 0:
#         return sess.get("last_r", (False, "Processing..."))

#     sess["proc_cnt"] = sess.get("proc_cnt",0) + 1

#     lighting = analyze_lighting(face_crop, sess)
#     ls       = sess.get("lighting_state", {})
#     br       = float(ls.get("brightness", 255))

#     # --- STRICT LIGHTING GATES ---
#     if br < 35.0 or lighting == "very_dark":
#         r = (False, "🌙 Too dark — please step into better light")
#         sess["last_r"] = r
#         return r
        
#     if br > 230.0 or lighting in ("overexposed", "very_bright"):
#         r = (False, "☀️ Too bright — please avoid harsh light")
#         sess["last_r"] = r
#         return r
#     # ----------------------------------

#     enhanced = enhance_for_lighting(face_crop, lighting)
#     q_ok, q_msg = check_face_quality(enhanced, lighting, sess)
#     if not q_ok:
#         sess["bad_q"] = sess.get("bad_q",0)+1
#         if sess["bad_q"] > 25:
#             r=(False,q_msg)
#             sess["last_r"]=r
#             return r
#     else:
#         sess["bad_q"] = 0

#     physics = extract_landmarks_and_physics(enhanced, bbox_metadata["size"])

#     if physics is None:
#         sess["noface_s"] = sess.get("noface_s",0)+1
#         stk = sess["noface_s"]
#         if stk >= Config.NO_FACE_FRAMES:
#             r=(False,"❌ No valid face detected")
#             sess["last_r"]=r
#             return r
#         if stk >= 4:
#             for k in ["phys_h","tot_d","mot_det","micro_h","micro_d","bio_h",
#                       "pln_h","trn_h","rig_h","aff_pr","aff_h","zm_h","rep_sigs",
#                       "mot_h","loop_hits","ham_h","prev_sig","photo_s","screen_s",
#                       "replay_s","dist_ps","phone_ps","zoom_ps","pm_s","llp_s",
#                       "llr_s","llv_s","spoof_av","prev_edges","prev_scr_br",
#                       "prev_rep","flicker","photo_dets"]:
#                 sess.pop(k, None)
#         r=(False,"Align face with camera" if stk>8 else "Face lost")
#         sess["last_r"]=r
#         return r
#     else:
#         sess["noface_s"] = 0
#         sess["last_physics"] = physics

#     blink_r = detect_blinks(sess, physics["ear_left"], physics["ear_right"])
#     micro_r = detect_micro_movements(sess, physics)
#     bio_mot = detect_biological_motion(sess, physics)

#     rigid_a = _rigid(sess, physics)
#     aff_a   = _affine(sess, physics)
#     plan_a  = _planar(sess, physics)
#     tex_a   = _tex_static(sess, enhanced)
#     tran_a  = _translation(sess, physics)
#     zoom_a  = _zoom_photo(sess, physics, bbox_metadata)

#     is_dist = bbox_metadata["face_ratio"] < Config.DIST_USER_THR

#     # OLD:
#     # run_heavy = (sess["proc_cnt"] % Config.SPOOF_EVERY_N == 0)
#     run_heavy = (sess["proc_cnt"] % max(1, int(runtime["spoof_every_n"])) == 0)
#     if run_heavy:
#         # FIX #6: Ensure original_frame is properly passed
#         _fr = original_frame if original_frame is not None else face_crop
#         _bbox = bbox_metadata.get("bbox",(0,0,face_crop.shape[1],face_crop.shape[0]))
        
#         # Only use bbox if we have the original frame; otherwise skip AI check conservatively
#         if original_frame is not None:
#             ai_live = check_spoof_onnx(_fr, _bbox)
#         else:
#             ai_live = 1.0  # Conservative: assume live if no original frame
        
#         sess.setdefault("ai_h", deque(maxlen=Config.AI_HIST_LEN)).append(ai_live)
#         sess["last_ai"] = ai_live

#         pr  = _detect_photo(face_crop, sess)
#         pre = _detect_photo(enhanced, sess)
#         pr  = pr  if pr.get("score",0)  >= pre.get("score",0)  else pre
#         pr["is_photo"]         = bool(pr.get("is_photo")  or pre.get("is_photo"))
#         pr["indicator_count"]  = max(pr.get("indicator_count",0), pre.get("indicator_count",0))
#         pr["confidence"]       = max(pr.get("confidence",0.0),    pre.get("confidence",0.0))

#         rr  = _detect_replay(face_crop, sess)
#         rre = _detect_replay(enhanced, sess)
#         rr  = rr  if rr.get("score",0)  >= rre.get("score",0)  else rre
#         rr["is_replay"] = bool(rr.get("is_replay") or rre.get("is_replay"))
#         rr["score"]     = max(rr.get("score",0), rre.get("score",0))

#         sr  = _detect_screen(face_crop, sess)
#         sre = _detect_screen(enhanced, sess)
#         sr  = sr  if sr.get("score",0)  >= sre.get("score",0)  else sre
#         sr["is_screen"] = bool(sr.get("is_screen") or sre.get("is_screen"))
#         sr["score"]     = max(sr.get("score",0), sre.get("score",0))

#         sess["last_pr"] = pr
#         sess["last_sr"] = sr
#         sess["last_rr"] = rr
#     else:
#         ai_live = sess.get("last_ai", 1.0)
#         pr  = sess.get("last_pr", {"is_photo":False,"indicator_count":0,"confidence":0,"score":0})
#         sr  = sess.get("last_sr", {"is_screen":False,"score":0})
#         rr  = sess.get("last_rr", {"is_replay":False,"score":0})

#     ms   = analyze_motion_state(sess, physics)
#     geom = detect_3d_geometry(sess, ms, is_dist)
#     linr = detect_linearity(sess, ms)

#     sess["last_linear"] = linr["linear"]
#     sess["last_parallax"] = geom["par"] > Config.PARALLAX_THR
    
#     surf_votes = sum([plan_a, rigid_a, aff_a, tran_a, tex_a, zoom_a])
#     sess["_spoof_surf_votes"] = surf_votes
    
#     if not ms["sufficient"]:
#         r = (False, "Analyzing Face...")
#         sess["last_r"]=r
#         return r

#     dark_mode    = lighting in ("very_dark","dark","backlit")
#     lc_thr       = 0.10 if dark_mode else 0.12
#     has_depth    = any([geom["par"]>Config.PARALLAX_THR, geom["yaw"]>Config.YAW_THR,
#                         geom["fish"]>Config.FISHEYE_THR, geom["zoom"], geom["strong"]])

#     # ── IMMEDIATE HARD REJECTS ──────────────────────────────────────────────
#     ai_hist = list(sess.get("ai_h", []))
#     # FIX #7: Only use AI average if we have sufficient history
#     if len(ai_hist) >= 2:
#         avg_ai = float(np.mean(ai_hist[-2:]))
#     else:
#         avg_ai = 1.0

#     # if len(ai_hist) >= 2 and avg_ai < 0.20:
#     #     r = (False, f"❌ Spoof Detected by AI ({avg_ai:.2f})")
#     #     sess["last_r"] = r
#     #     return r

#     # if sr["is_screen"] or sr.get("score", 0) > 45:
#     #     r = (False, "❌ Spoof Screen Detected")
#     #     sess["last_r"] = r
#     #     return r
        
#     # if rr["is_replay"] or rr.get("score", 0) > 45:
#     #     r = (False, "❌ Spoof Video Replay Detected")
#     #     sess["last_r"] = r
#     #     return r

#     is_mobile = sess.get("device") == "mobile"

#     ai_thr = 0.15 if is_mobile else 0.20

#     if len(ai_hist) >= 2 and avg_ai < ai_thr:
#         return False, f"❌ Spoof Detected by AI ({avg_ai:.2f})"


#     if sr["is_screen"] or sr.get("score", 0) > (55 if is_mobile else 45):
#         return (False, "❌ Spoof Screen Detected")
       

#     if rr["is_replay"] or rr.get("score", 0) > (60 if is_mobile else 45):
#         return (False, "❌ Spoof Video Replay Detected")


#     if (linr["linear"] or surf_votes >= 2) and not sess["last_parallax"] and avg_ai < 0.85:
#         r = (False, "❌ Spoof Printed Media (2D Plane)")
#         sess["last_r"] = r
#         return r
#     # ────────────────────────────────────────────────────────────────────────

#     has_live = (
#         blink_r["count"] >= 1         or
#         micro_r["consistency"] >= lc_thr or
#         micro_r["raw_dets"] >= 1      or
#         bio_mot
#     )

#     if surf_votes >= 2 or linr["linear"] or sr["is_screen"] or rr["is_replay"] or avg_ai < 0.60:
#         has_live = False
#         bio_mot = False
#         blink_seen = False
#         micro_r["consistency"] = 0.0
#         micro_r["raw_dets"] = 0

#     low_light = bool(ls.get("is_backlit") or lighting in ("very_dark","dark"))
#     raw_photo = bool(pr.get("is_photo",False))
#     sess["raw_ps"] = (sess.get("raw_ps",0)+1) if raw_photo else 0

#     if low_light:
#         sp_photo = (pr.get("score",0)>=78 and pr.get("indicator_count",0)>=3
#                     and pr.get("confidence",0)>=0.50 and not has_live
#                     and (sr.get("is_screen") or rr.get("is_replay") or surf_votes>=3))
#     else:
#         sp_photo = (pr.get("score",0)>=92 and pr.get("indicator_count",0)>=4
#                     and pr.get("confidence",0)>=0.62)

#     corroborated = (sr.get("is_screen") or rr.get("is_replay") or surf_votes >= (2 if low_light else 3))
#     confirmed_photo = sp_photo or (sess.get("raw_ps",0)>=2 and corroborated and not has_live)


#     is_mobile = sess.get("device") == "mobile"

#     if confirmed_photo and not has_live:
#         sess["photo_warning"] = True



#     # if confirmed_photo and not has_live:
#     #     r = (False, "❌ Spoof Printed Photo Detected")
#     #     sess["last_r"] = r
#     #     return r

#     if confirmed_photo and not has_live:
#         return False, "❌ Spoof Printed Photo Detected"
#     # if is_mobile and pr.get("score", 0) < 110:
#         # pass # allow (false positive case)

#     # else:
#         # return False, "❌ Spoof Printed Photo Detected"



#     mc_con     = micro_r["consistency"]
#     has_con_mc = mc_con >= Config.MICRO_CONSISTENCY
#     has_any_mc = micro_r["raw_dets"]>0 or mc_con>0.12
#     blink_seen = blink_r["count"] >= 1

#     ai_highly_confident = sess.get("last_ai", 1.0) > 0.88
    
#     if surf_votes >= 1 or linr["linear"]:
#         ai_highly_confident = False

#     live_anchor = (
#         blink_seen          or
#         bio_mot             or
#         has_con_mc          or
#         has_depth           or
#         ai_highly_confident
#     )

#     if sess.get("device") == "mobile":
#         if has_con_mc or bio_mot:
#             live_anchor = True

#     live_cues = sum([1 if blink_seen else 0, 
#                      1 if has_depth else 0, 
#                      1 if has_con_mc else 0, 
#                      1 if bio_mot else 0,
#                      1 if ai_highly_confident else 0])

#     def _feat():
#         f = []
#         if linr["is_3d"]:              f.append("3D")
#         if ai_highly_confident:        f.append("Live")
#         elif has_con_mc or has_any_mc: f.append(f"Live({int(mc_con*100)}%)")
#         if has_depth:                  f.append("Depth")
#         if bio_mot:                    f.append("Bio")
#         return "+".join(f) if f else "Verified"

#     sig = {
#         "bio":        bio_mot,
#         "con_micro":  has_con_mc,
#         "depth":      has_depth,
#         "rotation":   geom["rot"],
#         "parallax":   geom["par"] > Config.PARALLAX_THR,
#         "any_3d":     has_depth or geom["par"]>Config.PARALLAX_THR,
#         "blink":      blink_seen,
#         "strong_yaw": geom["yaw"] > 0.10,
#         "strong_3d":  geom["strong"],
#         "any_micro":  has_any_mc,
#         "ai_bonus":   ai_highly_confident,
#         "no_photo":   not confirmed_photo,
#         "no_screen":  not sr["is_screen"],
#         "no_replay":  not rr["is_replay"],
#         # "photo":      confirmed_photo,
#         "photo":      confirmed_photo and not sess.get("photo_warning", False),
#         "screen":     sr["is_screen"],
#         "replay":     rr["is_replay"],
#         "linear":     linr["linear"],
#         "no_depth":   not has_depth,
#         "static":     not (ms["has_motion"] or micro_r["consistency"]>0.12 or bio_mot),
#         "rigid":      rigid_a,
#         "planar":     plan_a,
#         "tex_st":     tex_a,
#         "trans":      tran_a,
#     }
#     scorer = LivenessScorer()
#     res    = scorer.score(sig)

#     # ── OCCLUSION & JUNK EMBEDDING PREVENTION ───────────────────────────────
#     eyes_closed = physics["ear_left"] < 0.14 and physics["ear_right"] < 0.14
#     face_occluded = physics["asymmetry"] > 0.38
    
#     if eyes_closed:
#         r = (False, "👀 Please open your eyes clearly")
#         sess["last_r"] = r
#         return r
        
#     if face_occluded:
#         r = (False, "✋ Face occluded - Please look straight")
#         sess["last_r"] = r
#         return r
#     # ────────────────────────────────────────────────────────────────────────

#     # ── EARLY ACCEPT ─────────────────────────────────────────────────────────
#     # FIX #7: Require minimum AI history samples before early accept
#     if (elapsed >= 1.0 and res["score"] >= Config.EARLY_ACCEPT_SCORE and
#         len(ai_hist) >= Config.AI_MIN_SAMPLES_EARLY_ACCEPT):
#         if live_anchor:
#             if live_cues < Config.MIN_LIVE_CUES:
#                 r=(False,"Almost there...")
#                 sess["last_r"]=r
#                 return r
            
#             _risk = _compute_spoof_risk(sess)
#             sess["spoof_risk_level"] = _risk
#             _strong_live = (sess.get("last_ai", 1.0) >= 0.85)
            
#             if _risk >= 3 and not _strong_live:
#                 sess["force_new_id"] = True
#             else:
#                 sess["force_new_id"] = False
                
#             r=(True, f"✅ {_feat()} [{res['score']}]")
#             sess["last_r"]=r
#             return r

#     # ── ACCEPT ───────────────────────────────────────────────────────────────
#     if res["decision"] == "ACCEPT":
#         if elapsed < Config.MIN_VERIFY_TIME:
#             r=(False,"Scanning...")
#             sess["last_r"]=r
#             return r
#         if not live_anchor:
#             r=(False,"Processing...")
#             sess["last_r"]=r
#             return r
#         if live_cues < Config.MIN_LIVE_CUES:
#             r=(False,"Almost there...")
#             sess["last_r"]=r
#             return r
            
#         _risk = _compute_spoof_risk(sess)
#         sess["spoof_risk_level"] = _risk
#         _strong_live = (sess.get("last_ai", 1.0) >= 0.85)
        
#         if _risk >= 3 and not _strong_live:
#             sess["force_new_id"] = True
#         else:
#             sess["force_new_id"] = False
            
#         r=(True, f"✅ {_feat()} [{res['score']}]")
#         sess["last_r"]=r
#         return r
    
#     # ── REJECT ────────────────────────────────────────────────────────────────
#     if res["decision"] == "REJECT":
#         if not res["live_ev"] and linr["linear"]:
#             return (False,"❌ 2D image detected")
#         if elapsed > Config.MAX_VERIFY_TIME:
#             return (False,"Verification timeout")
#         r=(False,f"Analyzing... [{res['score']}]")
#         sess["last_r"]=r
#         return r

#     # ── REVIEW ────────────────────────────────────────────────────────────────
#     parts = []
#     if linr["is_3d"]:    parts.append("3D✅")
#     if ai_highly_confident: parts.append("Live✅")
#     if has_depth:         parts.append("Depth✅")
#     if parts:
#         r=(False, f"{' '.join(parts)} [{res['score']}]")
#     else:
#         r=(False, "Analyzing Face...")
#     sess["last_r"]=r
#     return r

# def get_performance_stats(sess):
#     if "liveness_start" not in sess: return {}
#     el = time.time() - sess["liveness_start"]
#     fc = sess.get("frame_cnt",0); pc = sess.get("proc_cnt",0)
#     return {"hardware_mode": HARDWARE_MODE, "elapsed_time": el,
#             "total_frames": fc, "processed_frames": pc,
#             "fps": fc/el if el>0 else 0,
#             "processing_fps": pc/el if el>0 else 0,
#             "skip_ratio": 1-(pc/max(fc,1)),
#             "frame_skip": Config.FRAME_SKIP,
#             "worker_threads": WORKER_THREADS}

























# ##### This is the another verison of code its 2.24 we want to finalize the soluton that why we using this code also 



# import cv2
# import numpy as np
# import time
# import mediapipe as mp
# import threading
# from collections import deque
# from concurrent.futures import ThreadPoolExecutor
# import multiprocessing
# import os
# import logging

# logger = logging.getLogger(__name__)

# import onnxruntime as ort

# # ══════════════════════════════════════════════════════════════════════════════
# # MiniFASNet  load
# # ══════════════════════════════════════════════════════════════════════════════
# _SPOOF_MODEL_PATH = "./models/MiniFASNetV2.onnx"

# try:
#     if os.path.exists(_SPOOF_MODEL_PATH):
#         _so = ort.SessionOptions()
#         _so.intra_op_num_threads   = 2
#         _so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
#         spoof_session     = ort.InferenceSession(
#             _SPOOF_MODEL_PATH, sess_options=_so,
#             providers=["CPUExecutionProvider"])
#         _SPOOF_INPUT_NAME = spoof_session.get_inputs()[0].name
#         logger.info("✅ MiniFASNet loaded")
#     else:
#         logger.warning("⚠️  MiniFASNet not found — AI vote disabled")
#         spoof_session     = None
#         _SPOOF_INPUT_NAME = None
# except Exception as _e:
#     logger.error(f"MiniFASNet load error: {_e}")
#     spoof_session     = None
#     _SPOOF_INPUT_NAME = None

# # ══════════════════════════════════════════════════════════════════════════════
# # Hardware
# # ══════════════════════════════════════════════════════════════════════════════
# def _hw():
#     n = multiprocessing.cpu_count()
#     try:
#         import torch
#         if torch.cuda.is_available() and n >= 4:
#             return "high_performance"
#     except Exception:
#         pass
#     return "desktop" if n >= 4 else "embedded"

# HARDWARE_MODE  = _hw()
# WORKER_THREADS = {"high_performance": 3, "desktop": 2, "embedded": 1}[HARDWARE_MODE]
# executor       = ThreadPoolExecutor(max_workers=WORKER_THREADS)

# # ══════════════════════════════════════════════════════════════════════════════
# # MediaPipe
# # ══════════════════════════════════════════════════════════════════════════════
# _mp_lock    = threading.Lock()
# face_detector = mp.solutions.face_detection.FaceDetection(
#     model_selection=0, min_detection_confidence=0.45)
# face_mesh     = mp.solutions.face_mesh.FaceMesh(
#     static_image_mode=False, max_num_faces=1,
#     refine_landmarks=False,
#     min_detection_confidence=0.45, min_tracking_confidence=0.45)

# # ══════════════════════════════════════════════════════════════════════════════
# # Config
# # ══════════════════════════════════════════════════════════════════════════════
# class Config:
#     MIN_FACE_SIZE       = 70
#     # MIN_FACE_SIZE       = 50
#     MIN_BRIGHTNESS      = 8

#     GLOBAL_TIMEOUT      = 15.0
#     MAX_VERIFY_TIME     = 10.0
#     MIN_VERIFY_TIME     = 0.5          
#     REQUIRED_FRAMES     = 6  # Kept at 6 to ensure 2D math arrays fill properly

#     MIN_MOTION_THR      = 0.0007       
#     MICRO_FRAMES_MIN    = 4
#     MICRO_CONSISTENCY   = 0.18         
#     MICRO_VAR_LO        = 0.00004
#     MICRO_VAR_HI        = 0.028

#     PARALLAX_THR        = 0.0018
#     YAW_THR             = 0.028
#     FISHEYE_THR         = 0.0010
#     ASYM_THR            = 0.006
#     STRONG_3D_THR       = 0.006

#     LINEARITY_CORR      = 0.997
#     LINEARITY_ERR_MAX   = 0.0002

#     PHOTO_SCORE_THR     = 58
#     SCREEN_SCORE_THR    = 55   
#     REPLAY_SCORE_THR    = 55   
    
#     PHOTO_MIN_IND       = 3
#     GLOSSY_CNT_THR      = 2
#     PRINTER_FREQ_THR    = 0.17
#     MOIRE_THR           = 0.15

#     ACCEPT_SCORE        = 55           
#     REVIEW_SCORE        = 35
#     EARLY_ACCEPT_SCORE  = 80           

#     AI_MIN_ELAPSED      = 4.0
#     AI_HIST_LEN         = 12
#     AI_AVG_THRESHOLD    = 0.05         
#     AI_MIN_HEURISTICS   = 2
    
#     # FIX #2, #6: Increased zoom thresholds to prevent false positives
#     # from normal user movements like leaning back or slight head tilts
#     ZOOM_SC_CHANGE      = 0.25  # was 0.18: increased from 18% to 25%
#     ZOOM_SC_CONSIST     = 0.78  # was 0.72: increased from 72% to 78%
#     ZOOM_YAW_SPAN       = 0.020  # was 0.035: decreased from 3.5° to 2.0° (stricter)
#     ZOOM_EYE_SPAN       = 0.012  # was 0.016: decreased from 1.6% to 1.2%
#     ZOOM_FISH_SPAN      = 0.005  # was 0.007: decreased from 0.7% to 0.5%

#     EXTREME_DARK_FRAMES = 3
#     NO_FACE_FRAMES      = 45

#     MIN_LIVE_CUES       = 1            

#     DIST_USER_THR           = 0.15
#     DIST_PHOTO_BAND_MIN     = 0.05
#     DIST_PHOTO_BAND_MAX     = 0.18
#     DIST_PHOTO_VOTES        = 2
#     DIST_PHONE_BAND_MIN     = 0.015
#     DIST_PHONE_BAND_MAX     = 0.060
#     DIST_PHONE_VOTES        = 2

#     SIDE_DIFF_THR       = 52.0
#     BACKLIGHT_THR       = 24.0
#     MIN_LOCAL_CONTR     = 16.0
#     MIN_DYN_RANGE       = 24.0
#     OVEREXP_BRIGHT      = 228
#     OVEREXP_CONTR_MAX   = 28

#     # FRAME_SKIP          = 1
#     FRAME_SKIP          = 2

#     ENABLE_CACHE        = True
#     # SPOOF_EVERY_N       = 2
#     SPOOF_EVERY_N       = 3
    
#     # FIX #7: Minimum AI history for reliable averaging (prevent single-frame glitches)
#     AI_MIN_SAMPLES_EARLY_ACCEPT = 3  # Require at least 3 AI samples before early accept


# def get_runtime_profile(sess):
#     """
#     Runtime tuning layer for different camera/network conditions.
#     This does not replace the core liveness/spoof/lighting logic; it only
#     adapts timing and frame-budget requirements for slower mobile/tablet flows.
#     """
#     device = str((sess or {}).get("portable_client", (sess or {}).get("device", "desktop"))).lower()
#     is_portable = device in ("mobile", "tablet")

#     return {
#         "global_timeout": 26.0 if is_portable else Config.GLOBAL_TIMEOUT,
#         "frame_skip": 1 if is_portable else Config.FRAME_SKIP,
#         "required_frames": 4 if is_portable else Config.REQUIRED_FRAMES,
#         "spoof_every_n": 2 if is_portable else Config.SPOOF_EVERY_N,
#     }

# # ══════════════════════════════════════════════════════════════════════════════
# # Face detection
# # ══════════════════════════════════════════════════════════════════════════════
# def detect_face(frame, sess=None):
#     if frame is None or frame.size == 0:
#         return None, None
#     if sess and Config.ENABLE_CACHE and "last_bbox" in sess:
#         if sess.get("frames_since_det", 99) < 3:
#             sess["frames_since_det"] += 1
#             x, y, bw, bh = sess["last_bbox"]
#             H, W, _ = frame.shape
#             if 0 <= x < W and 0 <= y < H and x+bw <= W and y+bh <= H:
#                 fc = frame[y:y+bh, x:x+bw]
#                 try:
#                     fc = cv2.resize(fc, (256, 256))
#                     return fc, {"bbox": (x,y,bw,bh),
#                                 "center": (x+bw//2, y+bh//2),
#                                 "size": max(bw,bh),
#                                 "face_ratio": (bw*bh)/(H*W)}
#                 except Exception:
#                     pass

#     rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
#     with _mp_lock:
#         res = face_detector.process(rgb)
#     if not res.detections:
#         if sess: sess["frames_since_det"] = 0
#         return None, None

#     bb = res.detections[0].location_data.relative_bounding_box
#     H, W, _ = frame.shape
#     x  = max(0, int(bb.xmin * W));    y  = max(0, int(bb.ymin * H))
#     bw = min(int(bb.width  * W), W-x); bh = min(int(bb.height * H), H-y)


    
#     # if bw < Config.MIN_FACE_SIZE or bh < Config.MIN_FACE_SIZE:
#     #     if sess: sess["frames_since_det"] = 0
#     #     return None, None

#     min_face = 70 

#     if sess and sess.get("device") == "mobile":
#         min_face = 45 if sess.get("far_face") else 60

#     if bw < min_face or bh < min_face:
#         if sess: sess["frames_since_det"] = 0
#         return None, None

#     if sess:
#         sess["last_bbox"]       = (x, y, bw, bh)
#         sess["frames_since_det"]= 0

#     fc = frame[y:y+bh, x:x+bw]
#     try:
#         fc = cv2.resize(fc, (256, 256))
#     except Exception:
#         return None, None
#     return fc, {"bbox": (x,y,bw,bh), "center": (x+bw//2,y+bh//2),
#                 "size": max(bw,bh), "face_ratio": (bw*bh)/(H*W)}

# # ══════════════════════════════════════════════════════════════════════════════
# # Lighting
# # ══════════════════════════════════════════════════════════════════════════════
# def analyze_lighting(face, sess=None):
#     gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
#     H, W = gray.shape
#     br   = float(np.mean(gray))
#     co   = float(np.std(gray))
#     dy   = float(np.percentile(gray, 90) - np.percentile(gray, 10))
#     sd   = abs(float(np.mean(gray[:, :max(1,W//2)])) - float(np.mean(gray[:, max(1,W//2):])))
#     b    = max(8, min(H,W)//10)
#     ctr  = gray[b:H-b, b:W-b] if (H-2*b)>8 and (W-2*b)>8 else gray
#     bm   = np.ones_like(gray, dtype=np.uint8)
#     if ctr.shape != gray.shape: bm[b:H-b, b:W-b] = 0
#     bv   = gray[bm==1]
#     bdelta = float(np.mean(bv) if bv.size else br) - float(np.mean(ctr))
#     sr   = sd >= Config.SIDE_DIFF_THR  and co >= 12 and dy >= 18
#     br2  = bdelta >= Config.BACKLIGHT_THR and br < 145 and co >= 10
#     ov   = br >= Config.OVEREXP_BRIGHT and co <= Config.OVEREXP_CONTR_MAX
#     if sess is not None:
#         sess["side_s"] = (sess.get("side_s",0)+1) if sr  else 0
#         sess["back_s"] = (sess.get("back_s",0)+1) if br2 else 0
#         is_side = sess["side_s"] >= 2
#         is_back = sess["back_s"] >= 2
#     else:
#         is_side = sr; is_back = br2
#     if   ov:       cond = "overexposed"
#     elif is_back:  cond = "backlit"
#     elif is_side:  cond = "side_lit"
#     elif br < 40:  cond = "very_dark"
#     elif br < 80:  cond = "dark"
#     elif br < 160: cond = "normal"
#     elif br < 220: cond = "bright"
#     else:          cond = "very_bright"
#     if sess is not None:
#         sess["lighting_state"] = {"condition": cond, "brightness": br,
#                                   "contrast": co, "dynamic_range": dy,
#                                   "is_side_lit": is_side, "is_backlit": is_back,
#                                   "is_overexposed": ov, "border_delta": bdelta}
#     return cond

# def enhance_for_lighting(face, cond):
#     if cond in ("very_dark", "dark", "backlit"):
#         lab = cv2.cvtColor(face, cv2.COLOR_BGR2LAB)
#         l, a, b = cv2.split(lab)
#         clip = 3.2 if cond in ("very_dark","backlit") else 2.4
#         l    = cv2.createCLAHE(clipLimit=clip, tileGridSize=(8,8)).apply(l)
#         enh  = cv2.cvtColor(cv2.merge([l,a,b]), cv2.COLOR_LAB2BGR)
#         g    = 1.35 if cond in ("backlit","very_dark") else 1.20
#         lut  = np.array([((i/255)**(1/g))*255 for i in range(256)], dtype=np.uint8)
#         return cv2.LUT(enh, lut)

#     # OLD:    
#     # if cond in ("overexposed", "very_bright"):
#     #     g   = 0.60 if cond == "overexposed" else 0.75
#     #     lut = np.array([((i/255)**g)*255 for i in range(256)], dtype=np.uint8)
#     #     dk  = cv2.LUT(face, lut)
#     #     lab = cv2.cvtColor(dk, cv2.COLOR_BGR2LAB)
#     #     l, a, b = cv2.split(lab)
#     #     l   = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8,8)).apply(l)
#     #     return cv2.cvtColor(cv2.merge([l,a,b]), cv2.COLOR_LAB2BGR)
#     # return face

#     if cond in ("overexposed", "very_bright"):

#         # Device-AWARE FIX (CRITICAL)
#         # is_mobile = False

#         # if isinstance(cond, str) and hasattr(face, "shape"):
#             # we rely on session indirectly via brightness softness
#             # pass

#         # softer gamma for mobile-like condition

#         g   = 0.85 if cond == "overexposed" else 0.90
        
#         lut = np.array([((i/255)**g)*255 for i in range(256)], dtype=np.uint8)
#         dk  = cv2.LUT(face, lut)
        
#         lab = cv2.cvtColor(dk, cv2.COLOR_BGR2LAB)
#         l, a, b = cv2.split(lab)
        
#         #reduce CLAHE impact
#         l   = cv2.createCLAHE(clipLimit=1.2, tileGridSize=(8,8)).apply(l)
        
#         return cv2.cvtColor(cv2.merge([l,a,b]), cv2.COLOR_LAB2BGR)

#     # OLD:
#     # No default return existed here, so conditions such as "normal",
#     # "bright", "low_quality", and "side_lit" returned None.
#     return face

# def check_face_quality(face, cond, sess=None):
#     gray  = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
#     br    = float(np.mean(gray))
#     co    = float(np.std(gray))
#     dy    = float(np.percentile(gray,90) - np.percentile(gray,10))
#     thr   = {"very_dark":0.7,"dark":0.8,"normal":1.2,"bright":1.3,
#              "very_bright":1.4,"overexposed":0.6,"side_lit":0.9,"backlit":0.7}
#     ms    = thr.get(cond, 1.2)
#     sh    = float(cv2.Laplacian(gray, cv2.CV_64F).var())
#     if sh < ms and cond in ("very_dark","dark","backlit","side_lit","overexposed"):
#         eq = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8)).apply(gray)
#         sh = max(sh, float(cv2.Laplacian(eq, cv2.CV_64F).var()))
#     if sh < ms:
#         return False, "Focus camera or clean lens"
#     if cond == "overexposed":
#         return True, "Good"
#     minb = Config.MIN_BRIGHTNESS
#     if cond in ("very_dark","dark","side_lit","backlit"):
#         if co >= Config.MIN_LOCAL_CONTR and dy >= Config.MIN_DYN_RANGE:
#             minb = 5
#     if br < minb:
#         return False, "Too dark"
#     return True, "Good"

# # ══════════════════════════════════════════════════════════════════════════════
# # Heuristic anti-spoof detectors
# # ══════════════════════════════════════════════════════════════════════════════
# def _detect_photo(face_crop, sess):

#     if sess.get("relax_spoof"):
#         return {"score" : 0, "is_photo": False, "reasons": []}


#     score = 0; reasons = []; cfs = []
#     gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
#     sess.setdefault("photo_dets", deque(maxlen=10))

#     _, br = cv2.threshold(gray, 228, 255, cv2.THRESH_BINARY)
#     cnts, _ = cv2.findContours(br, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#     gs = [cv2.contourArea(c) for c in cnts
#           if 15 < cv2.contourArea(c) < 1000 and cv2.arcLength(c,True) > 0 and
#           4*np.pi*cv2.contourArea(c)/(cv2.arcLength(c,True)**2) > 0.3]
#     if len(gs) >= Config.GLOSSY_CNT_THR:
#         score += 30; reasons.append("glossy"); cfs.append(0.8)

#     hch = cv2.cvtColor(face_crop, cv2.COLOR_BGR2HSV)[:,:,0]
#     mag = np.abs(np.fft.fftshift(np.fft.fft2(hch)))
#     r, c = hch.shape; cr, cc = r//2, c//2
#     mk  = np.zeros((r,c), dtype=np.uint8)
#     cv2.circle(mk,(cc,cr),75,1,-1); cv2.circle(mk,(cc,cr),6,0,-1)
#     pr  = float(np.sum(mag*mk))/(float(np.sum(mag))+1e-6)
    
#     # if pr > Config.PRINTER_FREQ_THR:
#     #     score += 40; reasons.append("printer"); cfs.append(0.85)

#     thr = Config.PRINTER_FREQ_THR

#     # Adjust for mobile cameras

#     if sess.get("device") == "mobile":
#         thr += 0.05 # increase tolerance for mobile cameras

#     if pr > thr:
#         score += 40; reasons.append("printer"); cfs.append(0.85)

    

#     lap = cv2.Laplacian(gray, cv2.CV_64F)
#     tv, tu = np.var(lap), np.std(lap)
#     if 35 < tv < 400 and 7 < tu < 28:
#         score += 25; reasons.append("paper_tex"); cfs.append(0.7)

#     edges = cv2.Canny(gray, 40, 140)
#     if "prev_edges" in sess:
#         ec = float(np.sum(cv2.absdiff(edges,sess["prev_edges"])>0)) / edges.size
#         # if ec < 0.035:  
#         #     score += 25; reasons.append("static_edges"); cfs.append(0.80)

#         thr_ec = 0.035

#         if sess.get("device") == "mobile":
#             thr_ec += 0.015 # increase tolerance for mobile cameras

#         if sess.get("far_face"):
#             thr_ec += 0.02

#         if ec < thr_ec:  
#             score += 25; reasons.append("static_edges"); cfs.append(0.80)    
#     sess["prev_edges"] = edges.copy()

#     hf = cv2.cvtColor(face_crop, cv2.COLOR_BGR2HSV)
#     if np.std(hf[:,:,0]) < 15 and np.std(hf[:,:,1]) < 20:
#         score += 20; reasons.append("flat_color"); cfs.append(0.6)

#     sess["photo_dets"].append({"s": score, "n": len(reasons)})
#     if len(sess["photo_dets"]) >= 5:
#         sc_arr = [d["s"] for d in sess["photo_dets"]]
#         if np.mean(sc_arr) > 45 and np.std(sc_arr) < 15:
#             score += 20; reasons.append("consistent"); cfs.append(0.9)

#     ac = float(np.mean(cfs)) if cfs else 0.0
#     is_photo = (
#         (score >= 100 and len(reasons) >= 4 and ac >= 0.82) or
#         (score > Config.PHOTO_SCORE_THR and len(reasons) >= Config.PHOTO_MIN_IND and ac > 0.55)
#     )

#     if sess.get("far_face"):
#         score *= 0.7

#     return {"score": score, "is_photo": is_photo, "reasons": reasons,
#             "indicator_count": len(reasons), "confidence": ac, "printer_ratio": pr}

# def _detect_screen(face_crop, sess):

#     if sess.get("relax_spoof"):
#         return {"score": 0, "is_photo": False, "reasons": []} 


#     score = 0; reasons = []
#     gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    
#     _, bright = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY)
#     bright_pixels = np.sum(bright > 0)
#     if bright_pixels > 800: 
#         score += 25; reasons.append("screen_glare")

#     mag   = np.abs(np.fft.fftshift(np.fft.fft2(gray)))
#     rows, cols = gray.shape; cr, cc = rows//2, cols//2
#     mh    = np.zeros((rows,cols), dtype=np.uint8)
#     cv2.circle(mh,(cc,cr),100,1,-1); cv2.circle(mh,(cc,cr),60,0,-1)
#     mr    = float(np.sum(mag*mh))/(float(np.sum(mag))+1e-6)
    
#     if mr > Config.MOIRE_THR:
#         score += 40; reasons.append("moire")
#     if score > 35:
#         ac = cv2.matchTemplate(gray, gray[1:,1:], cv2.TM_CCOEFF_NORMED)
#         if np.max(ac) > 0.98:
#             score += 30; reasons.append("pixel_grid")
            
#     if "prev_scr_br" in sess:
#         bd = abs(float(np.mean(gray)) - sess["prev_scr_br"])
#         if 2.0 < bd < 5.0:
#             sess["flicker"] = sess.get("flicker",0)+1
#             if sess["flicker"] > 8:
#                 score += 25; reasons.append("flicker")
                
#     rp = np.mean(gray.astype(np.float32), axis=1); rp -= np.mean(rp)
#     if rp.size > 8:
#         sp = np.abs(np.fft.rfft(rp))
#         if sp.size > 3:
#             hf = sp[3:]
#             if float(np.max(hf))/(float(np.mean(hf))+1e-6) > 3.8:
#                 score += 25; reasons.append("banding")
                
#     sess["prev_scr_br"] = float(np.mean(gray))
#     is_screen = score >= Config.SCREEN_SCORE_THR and len(reasons) >= 2
#     return {"score": score, "is_screen": is_screen, "reasons": reasons, "moire": mr}

# def _detect_replay(face_crop, sess):
#     score = 0; reasons = []
#     gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
#     bv = [np.var(gray[i:i+8,j:j+8]) for i in range(0,gray.shape[0]-8,8) for j in range(0,gray.shape[1]-8,8)]
#     if np.std(bv) < 60:
#         score += 30; reasons.append("compression")
#     if "prev_rep" in sess:
#         mm = float(np.mean(cv2.absdiff(gray, sess["prev_rep"])))
#         sess.setdefault("mot_h", deque(maxlen=10)).append(mm)
#         if len(sess["mot_h"]) >= 10:
#             if np.var(list(sess["mot_h"])) < 2.0:
#                 score += 35; reasons.append("smooth_motion")
#             ma = np.array(sess["mot_h"], dtype=np.float32) - np.mean(sess["mot_h"])
#             dn = float(np.sum(ma*ma))+1e-6
#             for lag in (2,3,4,5):
#                 if ma.size>lag and float(np.sum(ma[:-lag]*ma[lag:]))/dn > 0.82:
#                     score += 25; reasons.append("periodic"); break
#     sm   = cv2.resize(gray,(24,24),interpolation=cv2.INTER_AREA)
#     sig  = (sm > float(np.median(sm))).astype(np.uint8).flatten()
#     sess.setdefault("rep_sigs", deque(maxlen=30)).append(sig)
#     lh = False
#     if len(sess["rep_sigs"]) >= 14:
#         lh = min((float(np.mean(sig != sess["rep_sigs"][-1-lg]))
#                   for lg in (6,7,8,9,10,11,12) if len(sess["rep_sigs"])>lg),
#                  default=1.0) < 0.055
#     sess["loop_hits"] = (sess.get("loop_hits",0)+1) if lh else max(0,sess.get("loop_hits",0)-1)
#     if sess["loop_hits"] >= 2:
#         score += 45; reasons.append("loop")
#     if "prev_sig" in sess:
#         sess.setdefault("ham_h", deque(maxlen=12)).append(float(np.mean(sig!=sess["prev_sig"])))
#         if len(sess["ham_h"])>=8 and sum(1 for h in sess["ham_h"] if h<0.020)>=4:
#             score += 30; reasons.append("frame_repeat")
#     sess["prev_sig"] = sig; sess["prev_rep"] = gray.copy()
#     is_r = (("loop" in reasons and ("frame_repeat" in reasons or "periodic" in reasons)) or
#             (score>=85 and len(reasons)>=2) or
#             (score>=Config.REPLAY_SCORE_THR and len(reasons)>=2))
#     return {"score": score, "is_replay": is_r, "reasons": reasons}

# # ══════════════════════════════════════════════════════════════════════════════
# # Landmarks & physics
# # ══════════════════════════════════════════════════════════════════════════════
# def extract_landmarks_and_physics(face_crop, bbox_size):
#     rgb = cv2.cvtColor(face_crop, cv2.COLOR_BGR2RGB)
#     with _mp_lock:
#         res = face_mesh.process(rgb)
#     if not res.multi_face_landmarks:
#         return None
#     lm   = res.multi_face_landmarks[0].landmark
#     H, W = face_crop.shape[:2]
#     nt   = np.array([lm[1].x, lm[1].y])
#     lc   = np.array([lm[234].x, lm[234].y])
#     rc   = np.array([lm[454].x, lm[454].y])
#     fw   = np.linalg.norm(lc - rc)
#     nw   = np.linalg.norm(np.array([lm[49].x,lm[49].y]) - np.array([lm[279].x,lm[279].y]))

#     def _ear(idx):
#         v  = np.linalg.norm(np.array([lm[idx[1]].x*W,lm[idx[1]].y*H]) -
#                             np.array([lm[idx[5]].x*W,lm[idx[5]].y*H]))
#         he = np.linalg.norm(np.array([lm[idx[0]].x*W,lm[idx[0]].y*H]) -
#                             np.array([lm[idx[3]].x*W,lm[idx[3]].y*H]))
#         return v / (he + 1e-6)

#     el   = _ear([33,159,158,133,153,145])
#     er   = _ear([362,386,385,263,380,374])
#     lew  = np.linalg.norm(np.array([lm[33].x,lm[33].y]) - np.array([lm[133].x,lm[133].y]))
#     rew  = np.linalg.norm(np.array([lm[362].x,lm[362].y]) - np.array([lm[263].x,lm[263].y]))
#     asym = abs(np.linalg.norm(lc-nt)-np.linalg.norm(rc-nt)) / (fw+1e-6)
#     yaw  = (nt[0] - (lc[0]+rc[0])/2) / (fw+1e-6)

#     return {"nose": nt, "face_width": fw, "fisheye_ratio": nw/(fw+1e-6),
#             "eye_ratio": lew/(rew+1e-6), "ear_left": el, "ear_right": er,
#             "asymmetry": asym, "bbox_size": bbox_size, "yaw_estimate": yaw,
#             "all_landmarks": lm}

# def detect_blinks(sess, ear_l, ear_r):
#     """
#     FIX #2: Blink state is now properly initialized in app.py reset_session_data(),
#     so this function won't suffer from persistent state across sessions.
#     """
#     sess.setdefault("blink_state", "open")
#     sess.setdefault("blink_cnt",   0)
#     sess.setdefault("blink_frm",   0)
#     ear = (ear_l + ear_r) / 2.0
#     if sess["blink_state"] == "open":
#         if ear < 0.18: sess["blink_state"]="closing"; sess["blink_frm"]=1
#     else:
#         sess["blink_frm"] += 1
#         if ear >= 0.18:
#             if 1 <= sess["blink_frm"] <= 10: sess["blink_cnt"] += 1
#             sess["blink_state"]="open"; sess["blink_frm"]=0
#     return {"count": sess["blink_cnt"]}

# def detect_micro_movements(sess, physics):
#     sess.setdefault("micro_h",  deque(maxlen=20))
#     sess.setdefault("micro_d",  deque(maxlen=15))
#     lm = physics.get("all_landmarks")
#     if not lm:
#         return {"has_micro": False, "consistency": 0.0, "raw_dets": 0}
#     nt = physics["nose"]
#     le = np.array([(lm[33].x+lm[133].x)/2, (lm[33].y+lm[133].y)/2])
#     re = np.array([(lm[362].x+lm[263].x)/2,(lm[362].y+lm[263].y)/2])
#     mc = np.array([(lm[61].x+lm[291].x)/2, (lm[61].y+lm[291].y)/2])
#     sess["micro_h"].append({"n":nt,"le":le,"re":re,"m":mc})
#     if len(sess["micro_h"]) < Config.MICRO_FRAMES_MIN:
#         return {"has_micro": False, "consistency": 0.0, "raw_dets": 0}
#     N  = np.array([h["n"]  for h in sess["micro_h"]])
#     LE = np.array([h["le"] for h in sess["micro_h"]])
#     RE = np.array([h["re"] for h in sess["micro_h"]])
#     M  = np.array([h["m"]  for h in sess["micro_h"]])
#     dets = []
#     if Config.MICRO_VAR_LO < np.var(np.diff(N[:,1])) < 0.026:
#         dets.append("breath")
#     all_p = np.concatenate([N,LE,RE,M])
#     mv = np.var(np.diff(all_p, axis=0))
#     if Config.MICRO_VAR_LO < mv < Config.MICRO_VAR_HI:
#         dets.append("tremor")
#     ec = (LE+RE)/2.0
#     if len(ec)>3 and np.sum(np.linalg.norm(np.diff(ec,axis=0),axis=1)>0.0003)>=1:
#         dets.append("saccade")
#     fc_pt = (N+M)/2.0
#     if 0.00003 < np.var(np.diff(fc_pt,axis=0)) < 0.016:
#         dets.append("nat_var")
#     ov = np.var(np.diff(N,axis=0))
#     ms2= np.linalg.norm(np.mean(np.diff(N,axis=0),axis=0))
#     if 0.00008 < ov < 0.015 and ms2 > 0.00008:
#         dets.append("movement")
#     sess["micro_d"].append(bool(dets))
#     cons = (float(np.mean(list(sess["micro_d"])))
#             if len(sess["micro_d"]) >= Config.MICRO_FRAMES_MIN else 0.0)
#     return {"has_micro": cons >= Config.MICRO_CONSISTENCY and bool(dets),
#             "consistency": cons, "raw_dets": len(dets)}

# def detect_biological_motion(sess, physics):
#     sess.setdefault("bio_h", deque(maxlen=12))
#     sess["bio_h"].append(physics["nose"])
#     if len(sess["bio_h"]) < 4:
#         return False
#     pts = np.array(sess["bio_h"])
#     vel = np.linalg.norm(np.diff(pts,axis=0),axis=1)
#     acc = np.diff(vel)
#     return float(np.std(vel)) > 0.00020 and float(np.std(acc)) > 0.00012

# def analyze_motion_state(sess, physics):
#     sess.setdefault("phys_h",  deque(maxlen=15))
#     sess.setdefault("tot_d",   0.0)
#     sess.setdefault("mot_det", False)
#     sess["phys_h"].append(physics)
#     runtime = get_runtime_profile(sess)
#     required_frames = int(runtime["required_frames"])
#     if len(sess["phys_h"]) > 1:
#         d = np.linalg.norm(physics["nose"] - sess["phys_h"][-2]["nose"])
#         sess["tot_d"] += d
#         if d > Config.MIN_MOTION_THR: sess["mot_det"] = True
#     # OLD:
#     # if len(sess["phys_h"]) < Config.REQUIRED_FRAMES:
#     if len(sess["phys_h"]) < required_frames:
#         return {"has_motion": sess["mot_det"], "sufficient": False, "disp": sess["tot_d"]}
#     s = sess["phys_h"][0]; e = sess["phys_h"][-1]
#     nm = np.linalg.norm(e["nose"]-s["nose"])
#     return {"has_motion": nm>Config.MIN_MOTION_THR or sess["mot_det"],
#             "sufficient": True, "disp": nm, "start": s, "end": e}

# def detect_3d_geometry(sess, ms, is_dist):
#     empty = {"rot": False, "zoom": False, "yaw": 0.0, "par": 0.0,
#              "fish": 0.0, "strong": False}
#     if not ms["sufficient"]: return empty
#     s = ms["start"]; e = ms["end"]
#     par  = abs(e["eye_ratio"] - s["eye_ratio"])
#     rot  = par >= Config.PARALLAX_THR
#     yaw  = abs(e["yaw_estimate"] - s["yaw_estimate"])
#     if yaw >= Config.YAW_THR: rot = True
#     adelta = max(abs(h["asymmetry"]-s["asymmetry"]) for h in sess["phys_h"])
#     if adelta >= Config.ASYM_THR: rot = True
#     fish = abs(e["fisheye_ratio"] - s["fisheye_ratio"])
#     zoom = fish >= Config.FISHEYE_THR or (is_dist and fish >= Config.FISHEYE_THR*0.6)
#     strong = (par > Config.STRONG_3D_THR or yaw > Config.YAW_THR*1.5
#               or fish > Config.FISHEYE_THR*2)
#     return {"rot": rot, "zoom": zoom, "yaw": yaw, "par": par, "fish": fish, "strong": strong}

# def detect_linearity(sess, ms):
#     e = {"linear": False, "is_3d": False, "corr": 0.0, "err": 0.0}
#     if not ms["sufficient"]: return e
#     hist = list(sess["phys_h"])
#     fws  = [h["face_width"] for h in hist]
#     nws  = [np.linalg.norm(np.array([h["all_landmarks"][49].x, h["all_landmarks"][49].y]) -
#                            np.array([h["all_landmarks"][279].x,h["all_landmarks"][279].y]))
#             for h in hist]
#     if len(fws) < max(5, Config.REQUIRED_FRAMES-1): return e
#     fw = np.array(fws); nw = np.array(nws)
#     sl, ic = np.polyfit(fw, nw, 1)
#     err    = float(np.std(nw - (sl*fw+ic)))
#     corr   = float(np.corrcoef(fw,nw)[0,1])
#     return {"linear": corr>Config.LINEARITY_CORR and err<Config.LINEARITY_ERR_MAX,
#             "is_3d": err>0.0006, "corr": corr, "err": err}

# def _rigid(sess, p):
#     sess.setdefault("rig_h", deque(maxlen=8))
#     lm = p["all_landmarks"]
#     le = np.array([lm[33].x,lm[33].y]); re = np.array([lm[263].x,lm[263].y])
#     ns = np.array([lm[1].x,lm[1].y]);   mo = np.array([lm[13].x,lm[13].y])
#     ed = np.linalg.norm(le-re)
#     sess["rig_h"].append((np.linalg.norm(ns-le)/(ed+1e-6),
#                           np.linalg.norm(mo-ns)/(ed+1e-6)))
#     if len(sess["rig_h"]) < 6: return False
#     return np.var(np.array(sess["rig_h"]),axis=0).mean() < 0.00002

# def _affine(sess, p):
#     lm  = p["all_landmarks"]
#     idx = [33,263,1,61,291,199,234,454]
#     cur = np.array([[lm[i].x,lm[i].y] for i in idx], dtype=np.float32)
#     if "aff_pr" not in sess:
#         sess["aff_pr"] = cur; sess.setdefault("aff_h", deque(maxlen=8)); return False
#     pr = sess["aff_pr"]; sess["aff_pr"] = cur
#     M, _ = cv2.estimateAffinePartial2D(pr, cur, method=cv2.LMEDS)
#     if M is None: sess["aff_h"].append(False); return False
#     pred = cv2.transform(pr[None,:,:], M)[0]
#     ok   = (float(np.mean(np.linalg.norm(cur-pr,axis=1)))>0.004 and
#             float(np.mean(np.linalg.norm(pred-cur,axis=1)))<0.0015)
#     sess["aff_h"].append(ok)
#     return float(np.mean(sess["aff_h"])) >= 0.70 if len(sess["aff_h"])>=5 else False

# def _planar(sess, p):
#     sess.setdefault("pln_h", deque(maxlen=6))
#     lm = p["all_landmarks"]
#     ns = np.array([lm[1].x,lm[1].y]); le = np.array([lm[234].x,lm[234].y]); re = np.array([lm[454].x,lm[454].y])
#     fw = np.linalg.norm(le-re)
#     sess["pln_h"].append(np.linalg.norm(ns-(le+re)/2)/(fw+1e-6))
#     return np.std(np.array(sess["pln_h"]))<0.0015 if len(sess["pln_h"])>=5 else False

# def _translation(sess, p):
#     sess.setdefault("trn_h", deque(maxlen=6))
#     lm = p["all_landmarks"]
#     ns = np.array([lm[1].x,lm[1].y])
#     sess["trn_h"].append([np.linalg.norm(np.array([lm[33].x,lm[33].y])-ns),
#                           np.linalg.norm(np.array([lm[263].x,lm[263].y])-ns),
#                           np.linalg.norm(np.array([lm[152].x,lm[152].y])-ns)])
#     if len(sess["trn_h"]) < 5: return False
#     h = np.array(sess["trn_h"]); n = h/(h.mean(axis=1,keepdims=True)+1e-6)
#     return np.var(n) < 0.0005

# def _zoom_photo(sess, p, meta):
#     """
#     FIX #2, #6: Adjusted zoom detection thresholds to prevent false positives
#     from normal user movements like leaning back or slight head tilts.
#     New thresholds:
#     - ZOOM_SC_CHANGE: 0.25 (was 0.18) - require 25% face size change
#     - ZOOM_SC_CONSIST: 0.78 (was 0.72) - require 78% monotonic direction
#     - ZOOM_YAW_SPAN: 0.020 (was 0.035) - stricter yaw span
#     - ZOOM_EYE_SPAN: 0.012 (was 0.016) - stricter eye ratio change
#     - ZOOM_FISH_SPAN: 0.005 (was 0.007) - stricter fisheye change
#     """
#     sess.setdefault("zm_h", deque(maxlen=8))
#     sess["zm_h"].append({"fr": float(meta.get("face_ratio",0)),
#                          "y":  float(p.get("yaw_estimate",0)),
#                          "e":  float(p.get("eye_ratio",0)),
#                          "f":  float(p.get("fisheye_ratio",0))})
#     if len(sess["zm_h"]) < 6: return False
#     h = list(sess["zm_h"])
#     R = np.array([x["fr"] for x in h], dtype=np.float32)
#     Y = np.array([x["y"]  for x in h], dtype=np.float32)
#     E = np.array([x["e"]  for x in h], dtype=np.float32)
#     F = np.array([x["f"]  for x in h], dtype=np.float32)
#     rsc = abs(R[-1]-R[0])/max(R[0],1e-6)
#     d = np.diff(R); nz = d[np.abs(d)>1e-5]
#     if nz.size < 4: return False
#     sc = max(float(np.mean(nz>0)), float(np.mean(nz<0)))
#     return (rsc>Config.ZOOM_SC_CHANGE and sc>Config.ZOOM_SC_CONSIST and
#             float(np.max(Y)-np.min(Y))<Config.ZOOM_YAW_SPAN and
#             float(np.max(E)-np.min(E))<Config.ZOOM_EYE_SPAN and
#             float(np.max(F)-np.min(F))<Config.ZOOM_FISH_SPAN)

# def _tex_static(sess, face_crop):
#     gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
#     sess.setdefault("tex_h", deque(maxlen=6))
#     sess["tex_h"].append(float(np.mean(np.abs(cv2.Laplacian(gray,cv2.CV_64F)))))
#     return np.std(np.array(sess["tex_h"])) < 0.15 if len(sess["tex_h"])>=5 else False


# def detect_camera_profile(face):
#     gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)

#     brightness = np.mean(gray)
#     sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()

#     if brightness < 60:
#         return "low_light"
#     elif brightness > 200:
#         return "overexposed"
#     elif sharpness < 50:
#         return "low_quality"
#     elif sharpness > 300:
#         return "over_sharp"
#     else:
#         return "normal"
    

# # ══════════════════════════════════════════════════════════════════════════════
# # MiniFASNet 
# # ══════════════════════════════════════════════════════════════════════════════
# def check_spoof_onnx(original_frame, bbox):
#     """
#     FIX #7: Added proper coordinate validation and fallback handling.
#     If original_frame has different dimensions than expected, validate bbox
#     coordinates are correct. If bbox is out of bounds for the frame, return
#     live probability 1.0 (conservative) and log the error.
#     """
#     if spoof_session is None or original_frame is None or original_frame.size == 0:
#         return 1.0
    
#     try:
#         x, y, bw, bh = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
#         H, W = original_frame.shape[:2]
        
#         # FIX #7: Validate bbox is in original frame coordinate space
#         if not (0 <= x < W and 0 <= y < H):
#             logger.warning(
#                 f"Spoof check bbox out of bounds: bbox=({x},{y},{bw},{bh}) "
#                 f"but frame is {W}x{H}. Returning conservative live_prob=1.0"
#             )
#             return 1.0
        
#         cx = x + bw//2; cy = y + bh//2
#         nw = int(bw * 2.2); nh = int(bh * 2.2)
#         x1 = cx - nw//2; y1 = cy - nh//2; x2 = x1 + nw; y2 = y1 + nh
        
#         # Validate cropping boundaries
#         if not (0 <= x1 < W and 0 <= y1 < H and x2 > 0 and y2 > 0):
#             logger.warning(f"Spoof check crop out of bounds, returning live_prob=1.0")
#             return 1.0
        
#         # Apply safe padding
#         pl = max(0, -x1)
#         pt = max(0, -y1)
#         pr2 = max(0, x2 - W)
#         pb = max(0, y2 - H)
        
#         crop = original_frame[max(0,y1):min(H,y2), max(0,x1):min(W,x2)]
#         if crop.size == 0:
#             logger.debug(f"Spoof check crop empty, returning live_prob=1.0")
#             return 1.0
        
#         if pl or pt or pr2 or pb:
#             crop = cv2.copyMakeBorder(crop, pt, pb, pl, pr2, cv2.BORDER_REPLICATE)
        
#         img = cv2.resize(crop, (80, 80), interpolation=cv2.INTER_LINEAR)
#         img = img.astype(np.float32)
#         img = np.ascontiguousarray(img.transpose(2, 0, 1))[np.newaxis]
        
#         out = spoof_session.run(None, {_SPOOF_INPUT_NAME: img})[0][0]
#         e = np.exp(out - out.max())
#         p = e / e.sum()
        
#         live_prob = float(p[1]) if len(p) > 1 else 1.0
#         return live_prob
        
#     except Exception as err:
#         logger.warning(f"Spoof ONNX error: {err}, returning conservative 1.0")
#         return 1.0

# # ══════════════════════════════════════════════════════════════════════════════
# # ArcFace eye alignment
# # ══════════════════════════════════════════════════════════════════════════════
# def align_face_for_arcface(original_frame, left_eye, right_eye, output_size=112):
#     """
#     FIX #8: Removed unused parameter. This function aligns a face for ArcFace
#     based on eye positions in the original frame coordinate system.
#     """
#     try:
#         lx, ly = float(left_eye[0]), float(left_eye[1])
#         rx, ry = float(right_eye[0]), float(right_eye[1])
        
#         dx = rx - lx
#         dy = ry - ly
#         angle = float(np.degrees(np.arctan2(dy, dx)))
        
#         ecx = (lx + rx) * 0.5
#         ecy = (ly + ry) * 0.5
#         H, W = original_frame.shape[:2]
        
#         M = cv2.getRotationMatrix2D((ecx, ecy), angle, 1.0)
        
#         rot = cv2.warpAffine(original_frame, M, (W, H),
#                              flags=cv2.INTER_LINEAR,
#                              borderMode=cv2.BORDER_REPLICATE)
        
#         ed = float(np.hypot(dx, dy))
#         cs = max(int(ed * 3.4), output_size)
#         cx = int(ecx)
#         cy = int(ecy + ed * 0.30)
#         half = cs // 2
#         x1 = cx - half
#         y1 = cy - half
#         x2 = cx + half
#         y2 = cy + half
        
#         pl = max(0, -x1)
#         pt = max(0, -y1)
#         pr2 = max(0, x2 - W)
#         pb = max(0, y2 - H)
#         crop = rot[max(0, y1):min(H, y2), max(0, x1):min(W, x2)]
        
#         if crop.size == 0:
#             return None
        
#         if pl or pt or pr2 or pb:
#             crop = cv2.copyMakeBorder(crop, pt, pb, pl, pr2, cv2.BORDER_REPLICATE)
        
#         return cv2.resize(crop, (output_size, output_size), interpolation=cv2.INTER_LINEAR)
#     except Exception as e:
#         logger.error(f"Alignment crashed: {e}")
#         return None

# # ══════════════════════════════════════════════════════════════════════════════
# # Liveness scorer
# # ══════════════════════════════════════════════════════════════════════════════
# class LivenessScorer:
#     W = {
#         "bio":       35, "con_micro": 30, "depth":     25,
#         "rotation":  20, "parallax":  15, "any_3d":    15,
#         "blink":     10, "strong_yaw":10, "strong_3d": 25,
#         "any_micro": 15, "ai_bonus":  40, 
#         "no_photo":  15, "no_screen":  5, "no_replay":  5,
#         "photo":   -150, "screen":   -30, "replay":   -30,
#         "linear":   -60, "no_depth": -20, "static":   -25,
#         "rigid":   -120, "planar":  -140, "tex_st":  -130,
#         "trans":   -160,
#     }

#     def score(self, sig):
#         total = sum(self.W[k] for k,v in sig.items() if v and k in self.W)
#         total = max(0, min(100, total))
#         live_ev = any([sig.get("bio"), sig.get("con_micro"), sig.get("depth"),
#                        sig.get("rotation"), sig.get("strong_3d"), sig.get("any_micro"), sig.get("ai_bonus")])
#         photo = sig.get("photo", False)
        
#         is_static = (sig.get("static") and not sig.get("con_micro")
#                      and not sig.get("any_micro") and not sig.get("bio"))
                     
#         if photo:
#             dec = "REJECT"; total = 0
#         elif is_static and not live_ev:
#             dec = "REJECT"; total = min(total, 20)
#         elif not live_ev and total < 20:
#             dec = "REJECT"
#         elif total >= Config.ACCEPT_SCORE and live_ev:
#             dec = "ACCEPT"
#         elif total >= Config.REVIEW_SCORE:
#             dec = "REVIEW"
#         else:
#             dec = "REJECT"
#         return {"score": total, "decision": dec, "live_ev": live_ev}

# def _compute_spoof_risk(sess):
#     """
#     Returns 0-3. Catches AI doubt, heuristics, and perfectly flat surfaces.
    
#     FIX #7: Improved AI history averaging. Now requires minimum samples
#     before trusting the AI average, preventing single-frame glitches.
#     """
#     risk = 0

#     ai_hist = list(sess.get("ai_h", []))
    
#     # FIX #7: Require minimum AI history before using it for risk assessment
#     if len(ai_hist) >= 2:
#         avg_ai = float(np.mean(ai_hist[-4:]))
#     else:
#         avg_ai = 1.0  # Conservative default if insufficient history

#     # Strict AI gate to protect against false spoof accusations
#     if avg_ai < 0.20:
#         risk += 3
#     elif avg_ai < 0.50:
#         risk += 2
#     elif avg_ai < 0.70:
#         risk += 1

#     pr = sess.get("last_pr", {})
#     sr = sess.get("last_sr", {})
#     rr = sess.get("last_rr", {})

#     if pr.get("is_photo"):
#         risk += 3
#     if sr.get("is_screen"):
#         risk += 2
#     if rr.get("is_replay"):
#         risk += 2

#     # --- THE PRINTED IMAGE DETECTOR ---
#     surf_votes = sess.get("_spoof_surf_votes", 0)
#     has_parallax = sess.get("last_parallax", True)
    
#     if surf_votes >= 2 and not has_parallax:
#         risk += 3  # It's a flat object!
#     # ----------------------------------

#     return min(risk, 3)

# # ══════════════════════════════════════════════════════════════════════════════
# # MAIN LIVENESS PIPELINE
# # ══════════════════════════════════════════════════════════════════════════════
# def check_liveness_production(face_crop, bbox_metadata, sess, original_frame=None):
#     """
#     Main liveness check pipeline. Returns (is_live, status_message).
    
#     Fixes applied:
#     - FIX #2: Zoom thresholds increased to prevent false positives
#     - FIX #3: ai_h properly initialized in reset_session_data()
#     - FIX #6: Proper bbox coordinate validation
#     - FIX #7: Minimum AI samples before early accept
#     """
#     if sess.get("liveness_start") is None:
#         sess["liveness_start"] = time.time()
#         sess["frame_cnt"]  = 0
#         sess["proc_cnt"]   = 0
#         return False, "Initializing..."

#     sess["frame_cnt"] = sess.get("frame_cnt",0) + 1
#     elapsed = time.time() - sess["liveness_start"]
#     runtime = get_runtime_profile(sess)

#     # OLD:
#     # if elapsed > Config.GLOBAL_TIMEOUT:
#     if elapsed > float(runtime["global_timeout"]):
#         return False, "Timeout - Try Again"

#     effective_frame_skip = max(1, int(runtime["frame_skip"]))

#     # OLD:
#     # if Config.FRAME_SKIP > 1 and sess["frame_cnt"] % Config.FRAME_SKIP != 0:
#     if effective_frame_skip > 1 and sess["frame_cnt"] % effective_frame_skip != 0:
#         return sess.get("last_r", (False, "Processing..."))

#     sess["proc_cnt"] = sess.get("proc_cnt",0) + 1

#     lighting = analyze_lighting(face_crop, sess)
#     ls       = sess.get("lighting_state", {})
#     br       = float(ls.get("brightness", 255))

#     # --- STRICT LIGHTING GATES ---
#     if br < 35.0 or lighting == "very_dark":
#         r = (False, "🌙 Too dark — please step into better light")
#         sess["last_r"] = r
#         return r
        
#     if br > 230.0 or lighting in ("overexposed", "very_bright"):
#         r = (False, "☀️ Too bright — please avoid harsh light")
#         sess["last_r"] = r
#         return r
#     # ----------------------------------

#     enhanced = enhance_for_lighting(face_crop, lighting)
#     q_ok, q_msg = check_face_quality(enhanced, lighting, sess)
#     if not q_ok:
#         sess["bad_q"] = sess.get("bad_q",0)+1
#         if sess["bad_q"] > 25:
#             r=(False,q_msg)
#             sess["last_r"]=r
#             return r
#     else:
#         sess["bad_q"] = 0

#     physics = extract_landmarks_and_physics(enhanced, bbox_metadata["size"])

#     if physics is None:
#         sess["noface_s"] = sess.get("noface_s",0)+1
#         stk = sess["noface_s"]
#         if stk >= Config.NO_FACE_FRAMES:
#             r=(False,"❌ No valid face detected")
#             sess["last_r"]=r
#             return r
#         if stk >= 4:
#             for k in ["phys_h","tot_d","mot_det","micro_h","micro_d","bio_h",
#                       "pln_h","trn_h","rig_h","aff_pr","aff_h","zm_h","rep_sigs",
#                       "mot_h","loop_hits","ham_h","prev_sig","photo_s","screen_s",
#                       "replay_s","dist_ps","phone_ps","zoom_ps","pm_s","llp_s",
#                       "llr_s","llv_s","spoof_av","prev_edges","prev_scr_br",
#                       "prev_rep","flicker","photo_dets"]:
#                 sess.pop(k, None)
#         r=(False,"Align face with camera" if stk>8 else "Face lost")
#         sess["last_r"]=r
#         return r
#     else:
#         sess["noface_s"] = 0
#         sess["last_physics"] = physics

#     blink_r = detect_blinks(sess, physics["ear_left"], physics["ear_right"])
#     micro_r = detect_micro_movements(sess, physics)
#     bio_mot = detect_biological_motion(sess, physics)

#     rigid_a = _rigid(sess, physics)
#     aff_a   = _affine(sess, physics)
#     plan_a  = _planar(sess, physics)
#     tex_a   = _tex_static(sess, enhanced)
#     tran_a  = _translation(sess, physics)
#     zoom_a  = _zoom_photo(sess, physics, bbox_metadata)

#     is_dist = bbox_metadata["face_ratio"] < Config.DIST_USER_THR

#     # OLD:
#     # run_heavy = (sess["proc_cnt"] % Config.SPOOF_EVERY_N == 0)
#     run_heavy = (sess["proc_cnt"] % max(1, int(runtime["spoof_every_n"])) == 0)
#     if run_heavy:
#         # FIX #6: Ensure original_frame is properly passed
#         _fr = original_frame if original_frame is not None else face_crop
#         _bbox = bbox_metadata.get("bbox",(0,0,face_crop.shape[1],face_crop.shape[0]))
        
#         # Only use bbox if we have the original frame; otherwise skip AI check conservatively
#         if original_frame is not None:
#             ai_live = check_spoof_onnx(_fr, _bbox)
#         else:
#             ai_live = 1.0  # Conservative: assume live if no original frame
        
#         sess.setdefault("ai_h", deque(maxlen=Config.AI_HIST_LEN)).append(ai_live)
#         sess["last_ai"] = ai_live

#         pr  = _detect_photo(face_crop, sess)
#         pre = _detect_photo(enhanced, sess)
#         pr  = pr  if pr.get("score",0)  >= pre.get("score",0)  else pre
#         pr["is_photo"]         = bool(pr.get("is_photo")  or pre.get("is_photo"))
#         pr["indicator_count"]  = max(pr.get("indicator_count",0), pre.get("indicator_count",0))
#         pr["confidence"]       = max(pr.get("confidence",0.0),    pre.get("confidence",0.0))

#         rr  = _detect_replay(face_crop, sess)
#         rre = _detect_replay(enhanced, sess)
#         rr  = rr  if rr.get("score",0)  >= rre.get("score",0)  else rre
#         rr["is_replay"] = bool(rr.get("is_replay") or rre.get("is_replay"))
#         rr["score"]     = max(rr.get("score",0), rre.get("score",0))

#         sr  = _detect_screen(face_crop, sess)
#         sre = _detect_screen(enhanced, sess)
#         sr  = sr  if sr.get("score",0)  >= sre.get("score",0)  else sre
#         sr["is_screen"] = bool(sr.get("is_screen") or sre.get("is_screen"))
#         sr["score"]     = max(sr.get("score",0), sre.get("score",0))

#         sess["last_pr"] = pr
#         sess["last_sr"] = sr
#         sess["last_rr"] = rr
#     else:
#         ai_live = sess.get("last_ai", 1.0)
#         pr  = sess.get("last_pr", {"is_photo":False,"indicator_count":0,"confidence":0,"score":0})
#         sr  = sess.get("last_sr", {"is_screen":False,"score":0})
#         rr  = sess.get("last_rr", {"is_replay":False,"score":0})

#     ms   = analyze_motion_state(sess, physics)
#     geom = detect_3d_geometry(sess, ms, is_dist)
#     linr = detect_linearity(sess, ms)

#     sess["last_linear"] = linr["linear"]
#     sess["last_parallax"] = geom["par"] > Config.PARALLAX_THR
    
#     surf_votes = sum([plan_a, rigid_a, aff_a, tran_a, tex_a, zoom_a])
#     sess["_spoof_surf_votes"] = surf_votes
    
#     if not ms["sufficient"]:
#         r = (False, "Analyzing Face...")
#         sess["last_r"]=r
#         return r

#     dark_mode    = lighting in ("very_dark","dark","backlit")
#     lc_thr       = 0.10 if dark_mode else 0.12
#     has_depth    = any([geom["par"]>Config.PARALLAX_THR, geom["yaw"]>Config.YAW_THR,
#                         geom["fish"]>Config.FISHEYE_THR, geom["zoom"], geom["strong"]])

#     # ── IMMEDIATE HARD REJECTS ──────────────────────────────────────────────
#     ai_hist = list(sess.get("ai_h", []))
#     # FIX #7: Only use AI average if we have sufficient history
#     if len(ai_hist) >= 2:
#         avg_ai = float(np.mean(ai_hist[-2:]))
#     else:
#         avg_ai = 1.0

#     # if len(ai_hist) >= 2 and avg_ai < 0.20:
#     #     r = (False, f"❌ Spoof Detected by AI ({avg_ai:.2f})")
#     #     sess["last_r"] = r
#     #     return r

#     # if sr["is_screen"] or sr.get("score", 0) > 45:
#     #     r = (False, "❌ Spoof Screen Detected")
#     #     sess["last_r"] = r
#     #     return r
        
#     # if rr["is_replay"] or rr.get("score", 0) > 45:
#     #     r = (False, "❌ Spoof Video Replay Detected")
#     #     sess["last_r"] = r
#     #     return r

#     is_mobile = sess.get("device") == "mobile"

#     ai_thr = 0.15 if is_mobile else 0.20

#     if len(ai_hist) >= 2 and avg_ai < ai_thr:
#         return False, f"❌ Spoof Detected by AI ({avg_ai:.2f})"


#     if sr["is_screen"] or sr.get("score", 0) > (55 if is_mobile else 45):
#         return (False, "❌ Spoof Screen Detected")
       

#     if rr["is_replay"] or rr.get("score", 0) > (60 if is_mobile else 45):
#         return (False, "❌ Spoof Video Replay Detected")


#     if (linr["linear"] or surf_votes >= 2) and not sess["last_parallax"] and avg_ai < 0.85:
#         r = (False, "❌ Spoof Printed Media (2D Plane)")
#         sess["last_r"] = r
#         return r
#     # ────────────────────────────────────────────────────────────────────────

#     has_live = (
#         blink_r["count"] >= 1         or
#         micro_r["consistency"] >= lc_thr or
#         micro_r["raw_dets"] >= 1      or
#         bio_mot
#     )

#     if surf_votes >= 2 or linr["linear"] or sr["is_screen"] or rr["is_replay"] or avg_ai < 0.60:
#         has_live = False
#         bio_mot = False
#         blink_seen = False
#         micro_r["consistency"] = 0.0
#         micro_r["raw_dets"] = 0

#     low_light = bool(ls.get("is_backlit") or lighting in ("very_dark","dark"))
#     raw_photo = bool(pr.get("is_photo",False))
#     sess["raw_ps"] = (sess.get("raw_ps",0)+1) if raw_photo else 0

#     if low_light:
#         sp_photo = (pr.get("score",0)>=78 and pr.get("indicator_count",0)>=3
#                     and pr.get("confidence",0)>=0.50 and not has_live
#                     and (sr.get("is_screen") or rr.get("is_replay") or surf_votes>=3))
#     else:
#         sp_photo = (pr.get("score",0)>=92 and pr.get("indicator_count",0)>=4
#                     and pr.get("confidence",0)>=0.62)

#     corroborated = (sr.get("is_screen") or rr.get("is_replay") or surf_votes >= (2 if low_light else 3))
#     confirmed_photo = sp_photo or (sess.get("raw_ps",0)>=2 and corroborated and not has_live)


#     is_mobile = sess.get("device") == "mobile"

#     if confirmed_photo and not has_live:
#         sess["photo_warning"] = True



#     # if confirmed_photo and not has_live:
#     #     r = (False, "❌ Spoof Printed Photo Detected")
#     #     sess["last_r"] = r
#     #     return r

#     if confirmed_photo and not has_live:
#         return False, "❌ Spoof Printed Photo Detected"
#     # if is_mobile and pr.get("score", 0) < 110:
#         # pass # allow (false positive case)

#     # else:
#         # return False, "❌ Spoof Printed Photo Detected"



#     mc_con     = micro_r["consistency"]
#     has_con_mc = mc_con >= Config.MICRO_CONSISTENCY
#     has_any_mc = micro_r["raw_dets"]>0 or mc_con>0.12
#     blink_seen = blink_r["count"] >= 1

#     ai_highly_confident = sess.get("last_ai", 1.0) > 0.88
    
#     if surf_votes >= 1 or linr["linear"]:
#         ai_highly_confident = False

#     live_anchor = (
#         blink_seen          or
#         bio_mot             or
#         has_con_mc          or
#         has_depth           or
#         ai_highly_confident
#     )

#     if sess.get("device") == "mobile":
#         if has_con_mc or bio_mot:
#             live_anchor = True

#     live_cues = sum([1 if blink_seen else 0, 
#                      1 if has_depth else 0, 
#                      1 if has_con_mc else 0, 
#                      1 if bio_mot else 0,
#                      1 if ai_highly_confident else 0])

#     def _feat():
#         f = []
#         if linr["is_3d"]:              f.append("3D")
#         if ai_highly_confident:        f.append("Live")
#         elif has_con_mc or has_any_mc: f.append(f"Live({int(mc_con*100)}%)")
#         if has_depth:                  f.append("Depth")
#         if bio_mot:                    f.append("Bio")
#         return "+".join(f) if f else "Verified"

#     sig = {
#         "bio":        bio_mot,
#         "con_micro":  has_con_mc,
#         "depth":      has_depth,
#         "rotation":   geom["rot"],
#         "parallax":   geom["par"] > Config.PARALLAX_THR,
#         "any_3d":     has_depth or geom["par"]>Config.PARALLAX_THR,
#         "blink":      blink_seen,
#         "strong_yaw": geom["yaw"] > 0.10,
#         "strong_3d":  geom["strong"],
#         "any_micro":  has_any_mc,
#         "ai_bonus":   ai_highly_confident,
#         "no_photo":   not confirmed_photo,
#         "no_screen":  not sr["is_screen"],
#         "no_replay":  not rr["is_replay"],
#         # "photo":      confirmed_photo,
#         "photo":      confirmed_photo and not sess.get("photo_warning", False),
#         "screen":     sr["is_screen"],
#         "replay":     rr["is_replay"],
#         "linear":     linr["linear"],
#         "no_depth":   not has_depth,
#         "static":     not (ms["has_motion"] or micro_r["consistency"]>0.12 or bio_mot),
#         "rigid":      rigid_a,
#         "planar":     plan_a,
#         "tex_st":     tex_a,
#         "trans":      tran_a,
#     }
#     scorer = LivenessScorer()
#     res    = scorer.score(sig)

#     # ── OCCLUSION & JUNK EMBEDDING PREVENTION ───────────────────────────────
#     eyes_closed = physics["ear_left"] < 0.14 and physics["ear_right"] < 0.14
#     face_occluded = physics["asymmetry"] > 0.38
    
#     if eyes_closed:
#         r = (False, "👀 Please open your eyes clearly")
#         sess["last_r"] = r
#         return r
        
#     if face_occluded:
#         r = (False, "✋ Face occluded - Please look straight")
#         sess["last_r"] = r
#         return r
#     # ────────────────────────────────────────────────────────────────────────

#     # ── EARLY ACCEPT ─────────────────────────────────────────────────────────
#     # FIX #7: Require minimum AI history samples before early accept
#     if (elapsed >= 1.0 and res["score"] >= Config.EARLY_ACCEPT_SCORE and
#         len(ai_hist) >= Config.AI_MIN_SAMPLES_EARLY_ACCEPT):
#         if live_anchor:
#             if live_cues < Config.MIN_LIVE_CUES:
#                 r=(False,"Almost there...")
#                 sess["last_r"]=r
#                 return r
            
#             _risk = _compute_spoof_risk(sess)
#             sess["spoof_risk_level"] = _risk
#             _strong_live = (sess.get("last_ai", 1.0) >= 0.85)
            
#             if _risk >= 3 and not _strong_live:
#                 sess["force_new_id"] = True
#             else:
#                 sess["force_new_id"] = False
                
#             r=(True, f"✅ {_feat()} [{res['score']}]")
#             sess["last_r"]=r
#             return r

#     # ── ACCEPT ───────────────────────────────────────────────────────────────
#     if res["decision"] == "ACCEPT":
#         if elapsed < Config.MIN_VERIFY_TIME:
#             r=(False,"Scanning...")
#             sess["last_r"]=r
#             return r
#         if not live_anchor:
#             r=(False,"Processing...")
#             sess["last_r"]=r
#             return r
#         if live_cues < Config.MIN_LIVE_CUES:
#             r=(False,"Almost there...")
#             sess["last_r"]=r
#             return r
            
#         _risk = _compute_spoof_risk(sess)
#         sess["spoof_risk_level"] = _risk
#         _strong_live = (sess.get("last_ai", 1.0) >= 0.85)
        
#         if _risk >= 3 and not _strong_live:
#             sess["force_new_id"] = True
#         else:
#             sess["force_new_id"] = False
            
#         r=(True, f"✅ {_feat()} [{res['score']}]")
#         sess["last_r"]=r
#         return r
    
#     # ── REJECT ────────────────────────────────────────────────────────────────
#     if res["decision"] == "REJECT":
#         if not res["live_ev"] and linr["linear"]:
#             return (False,"❌ 2D image detected")
#         if elapsed > Config.MAX_VERIFY_TIME:
#             return (False,"Verification timeout")
#         r=(False,f"Analyzing... [{res['score']}]")
#         sess["last_r"]=r
#         return r

#     # ── REVIEW ────────────────────────────────────────────────────────────────
#     parts = []
#     if linr["is_3d"]:    parts.append("3D✅")
#     if ai_highly_confident: parts.append("Live✅")
#     if has_depth:         parts.append("Depth✅")
#     if parts:
#         r=(False, f"{' '.join(parts)} [{res['score']}]")
#     else:
#         r=(False, "Analyzing Face...")
#     sess["last_r"]=r
#     return r

# def get_performance_stats(sess):
#     if "liveness_start" not in sess: return {}
#     el = time.time() - sess["liveness_start"]
#     fc = sess.get("frame_cnt",0); pc = sess.get("proc_cnt",0)
#     return {"hardware_mode": HARDWARE_MODE, "elapsed_time": el,
#             "total_frames": fc, "processed_frames": pc,
#             "fps": fc/el if el>0 else 0,
#             "processing_fps": pc/el if el>0 else 0,
#             "skip_ratio": 1-(pc/max(fc,1)),
#             "frame_skip": Config.FRAME_SKIP,
#             "worker_threads": WORKER_THREADS}




#################################### This is the version 2.28 we want to update something in this the update is very imp make the system independend and and new id genreation only happend when 85% sure the face is not matching with old ids 
##### This is the another version K 2.28

import cv2
import numpy as np
import time
import mediapipe as mp
import threading
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import multiprocessing
import os
import logging

logger = logging.getLogger(__name__)

import onnxruntime as ort

# ══════════════════════════════════════════════════════════════════════════════
# MiniFASNet  load
# ══════════════════════════════════════════════════════════════════════════════
_SPOOF_MODEL_PATH = "./models/MiniFASNetV2.onnx"

try:
    if os.path.exists(_SPOOF_MODEL_PATH):
        _so = ort.SessionOptions()
        _so.intra_op_num_threads   = 2
        _so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        spoof_session     = ort.InferenceSession(
            _SPOOF_MODEL_PATH, sess_options=_so,
            providers=["CPUExecutionProvider"])
        _SPOOF_INPUT_NAME = spoof_session.get_inputs()[0].name
        logger.info("✅ MiniFASNet loaded")
    else:
        logger.warning("⚠️  MiniFASNet not found — AI vote disabled")
        spoof_session     = None
        _SPOOF_INPUT_NAME = None
except Exception as _e:
    logger.error(f"MiniFASNet load error: {_e}")
    spoof_session     = None
    _SPOOF_INPUT_NAME = None

# ══════════════════════════════════════════════════════════════════════════════
# Hardware
# ══════════════════════════════════════════════════════════════════════════════
def _hw():
    n = multiprocessing.cpu_count()
    try:
        import torch
        if torch.cuda.is_available() and n >= 4:
            return "high_performance"
    except Exception:
        pass
    return "desktop" if n >= 4 else "embedded"

HARDWARE_MODE  = _hw()
WORKER_THREADS = {"high_performance": 3, "desktop": 2, "embedded": 1}[HARDWARE_MODE]
executor       = ThreadPoolExecutor(max_workers=WORKER_THREADS)

# ══════════════════════════════════════════════════════════════════════════════
# MediaPipe
# ══════════════════════════════════════════════════════════════════════════════
_mp_lock    = threading.Lock()
face_detector = mp.solutions.face_detection.FaceDetection(
    model_selection=0, min_detection_confidence=0.45)
face_mesh     = mp.solutions.face_mesh.FaceMesh(
    static_image_mode=False, max_num_faces=1,
    refine_landmarks=False,
    min_detection_confidence=0.45, min_tracking_confidence=0.45)

# ══════════════════════════════════════════════════════════════════════════════
# Config
# ══════════════════════════════════════════════════════════════════════════════
class Config:
    MIN_FACE_SIZE       = 70
    # MIN_FACE_SIZE       = 50
    MIN_BRIGHTNESS      = 8

    GLOBAL_TIMEOUT      = 15.0
    MAX_VERIFY_TIME     = 10.0
    MIN_VERIFY_TIME     = 0.5          
    REQUIRED_FRAMES     = 6  # Kept at 6 to ensure 2D math arrays fill properly

    MIN_MOTION_THR      = 0.0007       
    MICRO_FRAMES_MIN    = 4
    MICRO_CONSISTENCY   = 0.18         
    MICRO_VAR_LO        = 0.00004
    MICRO_VAR_HI        = 0.028

    PARALLAX_THR        = 0.0018
    YAW_THR             = 0.028
    FISHEYE_THR         = 0.0010
    ASYM_THR            = 0.006
    STRONG_3D_THR       = 0.006

    LINEARITY_CORR      = 0.997
    LINEARITY_ERR_MAX   = 0.0002

    PHOTO_SCORE_THR     = 58
    SCREEN_SCORE_THR    = 55   
    REPLAY_SCORE_THR    = 55   
    
    PHOTO_MIN_IND       = 3
    GLOSSY_CNT_THR      = 2
    PRINTER_FREQ_THR    = 0.17
    MOIRE_THR           = 0.15

    ACCEPT_SCORE        = 55           
    REVIEW_SCORE        = 35
    EARLY_ACCEPT_SCORE  = 80           

    AI_MIN_ELAPSED      = 4.0
    AI_HIST_LEN         = 12
    AI_AVG_THRESHOLD    = 0.05         
    AI_MIN_HEURISTICS   = 2
    
    # FIX #2, #6: Increased zoom thresholds to prevent false positives
    # from normal user movements like leaning back or slight head tilts
    ZOOM_SC_CHANGE      = 0.25  # was 0.18: increased from 18% to 25%
    ZOOM_SC_CONSIST     = 0.78  # was 0.72: increased from 72% to 78%
    ZOOM_YAW_SPAN       = 0.020  # was 0.035: decreased from 3.5° to 2.0° (stricter)
    ZOOM_EYE_SPAN       = 0.012  # was 0.016: decreased from 1.6% to 1.2%
    ZOOM_FISH_SPAN      = 0.005  # was 0.007: decreased from 0.7% to 0.5%

    EXTREME_DARK_FRAMES = 3
    NO_FACE_FRAMES      = 45

    MIN_LIVE_CUES       = 1            

    DIST_USER_THR           = 0.15
    DIST_PHOTO_BAND_MIN     = 0.05
    DIST_PHOTO_BAND_MAX     = 0.18
    DIST_PHOTO_VOTES        = 2
    DIST_PHONE_BAND_MIN     = 0.015
    DIST_PHONE_BAND_MAX     = 0.060
    DIST_PHONE_VOTES        = 2

    SIDE_DIFF_THR       = 52.0
    BACKLIGHT_THR       = 24.0
    MIN_LOCAL_CONTR     = 16.0
    MIN_DYN_RANGE       = 24.0
    OVEREXP_BRIGHT      = 228
    OVEREXP_CONTR_MAX   = 28

    # FRAME_SKIP          = 1
    FRAME_SKIP          = 2

    ENABLE_CACHE        = True
    # SPOOF_EVERY_N       = 2
    SPOOF_EVERY_N       = 3
    
    # FIX #7: Minimum AI history for reliable averaging (prevent single-frame glitches)
    AI_MIN_SAMPLES_EARLY_ACCEPT = 3  # Require at least 3 AI samples before early accept


def get_runtime_profile(sess):
    """
    Runtime tuning layer for different camera/network conditions.
    This does not replace the core liveness/spoof/lighting logic; it only
    adapts timing and frame-budget requirements for slower mobile/tablet flows.
    """
    device = str((sess or {}).get("portable_client", (sess or {}).get("device", "desktop"))).lower()
    is_portable = device in ("mobile", "tablet")

    return {

        "global_timeout": 18.0 if is_portable else Config.GLOBAL_TIMEOUT,
        "max_verify_time": 7.0 if is_portable else Config.MAX_VERIFY_TIME,
        "frame_skip": 1 if is_portable else Config.FRAME_SKIP,

        "required_frames": 3 if is_portable else Config.REQUIRED_FRAMES,
        "spoof_every_n": 3 if is_portable else Config.SPOOF_EVERY_N,
    }

# ══════════════════════════════════════════════════════════════════════════════
# Face detection
# ══════════════════════════════════════════════════════════════════════════════
def detect_face(frame, sess=None):
    if frame is None or frame.size == 0:
        return None, None
    if sess and Config.ENABLE_CACHE and "last_bbox" in sess:
        # if sess.get("frames_since_det", 99) < 3:
        if sess.get("frames_since_det", 99) < 1:
            sess["frames_since_det"] += 1
            x, y, bw, bh = sess["last_bbox"]
            H, W, _ = frame.shape
            if 0 <= x < W and 0 <= y < H and x+bw <= W and y+bh <= H:
                fc = frame[y:y+bh, x:x+bw]
                try:
                    fc = cv2.resize(fc, (224, 224))
                    return fc, {"bbox": (x,y,bw,bh),
                                "center": (x+bw//2, y+bh//2),
                                "size": max(bw,bh),
                                "face_ratio": (bw*bh)/(H*W)}
                except Exception:
                    pass

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    with _mp_lock:
        res = face_detector.process(rgb)
    if not res.detections:
        if sess: sess["frames_since_det"] = 0
        return None, None

    bb = res.detections[0].location_data.relative_bounding_box
    H, W, _ = frame.shape
    x  = max(0, int(bb.xmin * W));    y  = max(0, int(bb.ymin * H))
    bw = min(int(bb.width  * W), W-x); bh = min(int(bb.height * H), H-y)


    min_face = 70 

    device = str(
        sess.get("portable_client", sess.get("device", "desktop"))
    ).lower()

    if sess and sess.get("type") == "register":

        if device in ("mobile", "tablet"):
            min_face = 55 if sess.get("far_face") else 60
        
        else: 
            min_face = 70

    elif device in ("mobile", "tablet"):
        min_face = 50 if sess.get("far_face") else 60

    else:
        min_face = 70

    if bw < min_face or bh < min_face:
        if sess: sess["frames_since_det"] = 0
        return None, None

    if sess:
        sess["last_bbox"]       = (x, y, bw, bh)
        sess["frames_since_det"]= 0

    fc = frame[y:y+bh, x:x+bw]
    try:
        # fc = cv2.resize(fc, (256, 256))
        fc = cv2.resize(fc, (224, 224))
    except Exception:
        return None, None
    return fc, {"bbox": (x,y,bw,bh), "center": (x+bw//2,y+bh//2),
                "size": max(bw,bh), "face_ratio": (bw*bh)/(H*W)}

# ══════════════════════════════════════════════════════════════════════════════
# Lighting
# ══════════════════════════════════════════════════════════════════════════════
def analyze_lighting(face, sess=None):
    gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
    H, W = gray.shape
    br   = float(np.mean(gray))
    co   = float(np.std(gray))
    dy   = float(np.percentile(gray, 90) - np.percentile(gray, 10))
    sd   = abs(float(np.mean(gray[:, :max(1,W//2)])) - float(np.mean(gray[:, max(1,W//2):])))
    b    = max(8, min(H,W)//10)
    ctr  = gray[b:H-b, b:W-b] if (H-2*b)>8 and (W-2*b)>8 else gray
    bm   = np.ones_like(gray, dtype=np.uint8)
    if ctr.shape != gray.shape: bm[b:H-b, b:W-b] = 0
    bv   = gray[bm==1]
    bdelta = float(np.mean(bv) if bv.size else br) - float(np.mean(ctr))
    sr   = sd >= Config.SIDE_DIFF_THR  and co >= 12 and dy >= 18
    br2  = bdelta >= Config.BACKLIGHT_THR and br < 145 and co >= 10
    ov   = br >= Config.OVEREXP_BRIGHT and co <= Config.OVEREXP_CONTR_MAX
    if sess is not None:
        sess["side_s"] = (sess.get("side_s",0)+1) if sr  else 0
        sess["back_s"] = (sess.get("back_s",0)+1) if br2 else 0
        is_side = sess["side_s"] >= 2
        is_back = sess["back_s"] >= 2
    else:
        is_side = sr; is_back = br2
    if   ov:       cond = "overexposed"
    elif is_back:  cond = "backlit"
    elif is_side:  cond = "side_lit"
    elif br < 40:  cond = "very_dark"
    elif br < 80:  cond = "dark"
    elif br < 160: cond = "normal"
    elif br < 220: cond = "bright"
    else:          cond = "very_bright"
    if sess is not None:
        sess["lighting_state"] = {"condition": cond, "brightness": br,
                                  "contrast": co, "dynamic_range": dy,
                                  "is_side_lit": is_side, "is_backlit": is_back,
                                  "is_overexposed": ov, "border_delta": bdelta}
    return cond

def enhance_for_lighting(face, cond):
    if cond in ("very_dark", "dark", "backlit"):
        lab = cv2.cvtColor(face, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clip = 3.2 if cond in ("very_dark","backlit") else 2.4
        l    = cv2.createCLAHE(clipLimit=clip, tileGridSize=(8,8)).apply(l)
        enh  = cv2.cvtColor(cv2.merge([l,a,b]), cv2.COLOR_LAB2BGR)
        g    = 1.35 if cond in ("backlit","very_dark") else 1.20
        lut  = np.array([((i/255)**(1/g))*255 for i in range(256)], dtype=np.uint8)
        return cv2.LUT(enh, lut)
    if cond in ("overexposed", "very_bright"):
        g   = 0.85 if cond == "overexposed" else 0.90
        lut = np.array([((i/255)**g)*255 for i in range(256)], dtype=np.uint8)
        dk  = cv2.LUT(face, lut)
        lab = cv2.cvtColor(dk, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        l   = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8,8)).apply(l)
        return cv2.cvtColor(cv2.merge([l,a,b]), cv2.COLOR_LAB2BGR)
    return face

def check_face_quality(face, cond, sess=None):
    gray  = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
    br    = float(np.mean(gray))
    co    = float(np.std(gray))
    dy    = float(np.percentile(gray,90) - np.percentile(gray,10))
    thr   = {"very_dark":0.7,"dark":0.8,"normal":1.2,"bright":1.3,
             "very_bright":1.4,"overexposed":0.6,"side_lit":0.9,"backlit":0.7}
    ms    = thr.get(cond, 1.2)
    sh    = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if sh < ms and cond in ("very_dark","dark","backlit","side_lit","overexposed"):
        eq = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8)).apply(gray)
        sh = max(sh, float(cv2.Laplacian(eq, cv2.CV_64F).var()))
    if sh < ms:
        return False, "Focus camera or clean lens"
    if cond == "overexposed":
        return True, "Good"
    minb = Config.MIN_BRIGHTNESS
    if cond in ("very_dark","dark","side_lit","backlit"):
        if co >= Config.MIN_LOCAL_CONTR and dy >= Config.MIN_DYN_RANGE:
            minb = 5
    if br < minb:
        return False, "Too dark"
    return True, "Good"

# ══════════════════════════════════════════════════════════════════════════════
# Heuristic anti-spoof detectors
# ══════════════════════════════════════════════════════════════════════════════
def _detect_photo(face_crop, sess):

    if sess.get("relax_spoof"):
        return {"score" : 0, "is_photo": False, "reasons": []}


    score = 0; reasons = []; cfs = []
    gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    sess.setdefault("photo_dets", deque(maxlen=10))

    _, br = cv2.threshold(gray, 228, 255, cv2.THRESH_BINARY)
    cnts, _ = cv2.findContours(br, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    gs = [cv2.contourArea(c) for c in cnts
          if 15 < cv2.contourArea(c) < 1000 and cv2.arcLength(c,True) > 0 and
          4*np.pi*cv2.contourArea(c)/(cv2.arcLength(c,True)**2) > 0.3]
    if len(gs) >= Config.GLOSSY_CNT_THR:
        score += 30; reasons.append("glossy"); cfs.append(0.8)

    hch = cv2.cvtColor(face_crop, cv2.COLOR_BGR2HSV)[:,:,0]
    mag = np.abs(np.fft.fftshift(np.fft.fft2(hch)))
    r, c = hch.shape; cr, cc = r//2, c//2
    mk  = np.zeros((r,c), dtype=np.uint8)
    cv2.circle(mk,(cc,cr),75,1,-1); cv2.circle(mk,(cc,cr),6,0,-1)
    pr  = float(np.sum(mag*mk))/(float(np.sum(mag))+1e-6)
    

    thr = Config.PRINTER_FREQ_THR

    # Adjust for mobile cameras

    if sess.get("device") == "mobile":
        thr += 0.05 # increase tolerance for mobile cameras

    if pr > thr:
        score += 40; reasons.append("printer"); cfs.append(0.85)

    

    lap = cv2.Laplacian(gray, cv2.CV_64F)
    tv, tu = np.var(lap), np.std(lap)
    if 35 < tv < 400 and 7 < tu < 28:
        score += 25; reasons.append("paper_tex"); cfs.append(0.7)

    edges = cv2.Canny(gray, 40, 140)
    if "prev_edges" in sess:
        ec = float(np.sum(cv2.absdiff(edges,sess["prev_edges"])>0)) / edges.size
        # if ec < 0.035:  
        #     score += 25; reasons.append("static_edges"); cfs.append(0.80)

        thr_ec = 0.035

        if sess.get("device") == "mobile":
            # thr_ec += 0.015 # increase tolerance for mobile cameras
            thr_ec += 0.04 # increase tolerance for mobile cameras

        if sess.get("far_face"):
            thr_ec += 0.02

        if ec < thr_ec:  
            score += 25; reasons.append("static_edges"); cfs.append(0.80)    
    sess["prev_edges"] = edges.copy()

    hf = cv2.cvtColor(face_crop, cv2.COLOR_BGR2HSV)
    if np.std(hf[:,:,0]) < 15 and np.std(hf[:,:,1]) < 20:
        score += 20; reasons.append("flat_color"); cfs.append(0.6)

    sess["photo_dets"].append({"s": score, "n": len(reasons)})
    if len(sess["photo_dets"]) >= 5:
        sc_arr = [d["s"] for d in sess["photo_dets"]]
        if np.mean(sc_arr) > 45 and np.std(sc_arr) < 15:
            score += 20; reasons.append("consistent"); cfs.append(0.9)

    ac = float(np.mean(cfs)) if cfs else 0.0
    is_photo = (
        (score >= 100 and len(reasons) >= 4 and ac >= 0.82) or
        (score > Config.PHOTO_SCORE_THR and len(reasons) >= Config.PHOTO_MIN_IND and ac > 0.55)
    )

    if sess.get("far_face"):
        # score *= 0.7
        score *= 0.45

    return {"score": score, "is_photo": is_photo, "reasons": reasons,
            "indicator_count": len(reasons), "confidence": ac, "printer_ratio": pr}

def _detect_screen(face_crop, sess):

    if sess.get("relax_spoof"):
        return {"score": 0, "is_photo": False, "reasons": []} 


    score = 0; reasons = []
    gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    
    _, bright = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY)
    bright_pixels = np.sum(bright > 0)
    if bright_pixels > 800: 
        score += 25; reasons.append("screen_glare")

    mag   = np.abs(np.fft.fftshift(np.fft.fft2(gray)))
    rows, cols = gray.shape; cr, cc = rows//2, cols//2
    mh    = np.zeros((rows,cols), dtype=np.uint8)
    cv2.circle(mh,(cc,cr),100,1,-1); cv2.circle(mh,(cc,cr),60,0,-1)
    mr    = float(np.sum(mag*mh))/(float(np.sum(mag))+1e-6)
    
    if mr > Config.MOIRE_THR:
        score += 40; reasons.append("moire")
    if score > 35:
        ac = cv2.matchTemplate(gray, gray[1:,1:], cv2.TM_CCOEFF_NORMED)
        if np.max(ac) > 0.98:
            score += 30; reasons.append("pixel_grid")
            
    if "prev_scr_br" in sess:
        bd = abs(float(np.mean(gray)) - sess["prev_scr_br"])
        if 2.0 < bd < 5.0:
            sess["flicker"] = sess.get("flicker",0)+1
            if sess["flicker"] > 8:
                score += 25; reasons.append("flicker")
                
    rp = np.mean(gray.astype(np.float32), axis=1); rp -= np.mean(rp)
    if rp.size > 8:
        sp = np.abs(np.fft.rfft(rp))
        if sp.size > 3:
            hf = sp[3:]
            if float(np.max(hf))/(float(np.mean(hf))+1e-6) > 3.8:
                score += 25; reasons.append("banding")
                
    sess["prev_scr_br"] = float(np.mean(gray))
    is_screen = score >= Config.SCREEN_SCORE_THR and len(reasons) >= 2
    return {"score": score, "is_screen": is_screen, "reasons": reasons, "moire": mr}

def _detect_replay(face_crop, sess):
    score = 0; reasons = []
    gray  = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    bv = [np.var(gray[i:i+8,j:j+8]) for i in range(0,gray.shape[0]-8,8) for j in range(0,gray.shape[1]-8,8)]
    if np.std(bv) < 60:
        score += 30; reasons.append("compression")
    if "prev_rep" in sess:
        mm = float(np.mean(cv2.absdiff(gray, sess["prev_rep"])))
        sess.setdefault("mot_h", deque(maxlen=10)).append(mm)
        if len(sess["mot_h"]) >= 10:
            if np.var(list(sess["mot_h"])) < 2.0:
                score += 35; reasons.append("smooth_motion")
            ma = np.array(sess["mot_h"], dtype=np.float32) - np.mean(sess["mot_h"])
            dn = float(np.sum(ma*ma))+1e-6
            for lag in (2,3,4,5):
                if ma.size>lag and float(np.sum(ma[:-lag]*ma[lag:]))/dn > 0.82:
                    score += 25; reasons.append("periodic"); break
    sm   = cv2.resize(gray,(24,24),interpolation=cv2.INTER_AREA)
    sig  = (sm > float(np.median(sm))).astype(np.uint8).flatten()
    sess.setdefault("rep_sigs", deque(maxlen=30)).append(sig)
    lh = False
    if len(sess["rep_sigs"]) >= 14:
        lh = min((float(np.mean(sig != sess["rep_sigs"][-1-lg]))
                  for lg in (6,7,8,9,10,11,12) if len(sess["rep_sigs"])>lg),
                 default=1.0) < 0.055
    sess["loop_hits"] = (sess.get("loop_hits",0)+1) if lh else max(0,sess.get("loop_hits",0)-1)
    if sess["loop_hits"] >= 2:
        score += 45; reasons.append("loop")
    if "prev_sig" in sess:
        sess.setdefault("ham_h", deque(maxlen=12)).append(float(np.mean(sig!=sess["prev_sig"])))
        if len(sess["ham_h"])>=8 and sum(1 for h in sess["ham_h"] if h<0.020)>=4:
            score += 30; reasons.append("frame_repeat")
    sess["prev_sig"] = sig; sess["prev_rep"] = gray.copy()
    is_r = (("loop" in reasons and ("frame_repeat" in reasons or "periodic" in reasons)) or
            (score>=85 and len(reasons)>=2) or
            (score>=Config.REPLAY_SCORE_THR and len(reasons)>=2))
    return {"score": score, "is_replay": is_r, "reasons": reasons}

# ══════════════════════════════════════════════════════════════════════════════
# Landmarks & physics
# ══════════════════════════════════════════════════════════════════════════════
def extract_landmarks_and_physics(face_crop, bbox_size):
    rgb = cv2.cvtColor(face_crop, cv2.COLOR_BGR2RGB)
    with _mp_lock:
        res = face_mesh.process(rgb)
    if not res.multi_face_landmarks:
        return None
    lm   = res.multi_face_landmarks[0].landmark
    H, W = face_crop.shape[:2]
    nt   = np.array([lm[1].x, lm[1].y])
    lc   = np.array([lm[234].x, lm[234].y])
    rc   = np.array([lm[454].x, lm[454].y])
    fw   = np.linalg.norm(lc - rc)
    nw   = np.linalg.norm(np.array([lm[49].x,lm[49].y]) - np.array([lm[279].x,lm[279].y]))

    def _ear(idx):
        v  = np.linalg.norm(np.array([lm[idx[1]].x*W,lm[idx[1]].y*H]) -
                            np.array([lm[idx[5]].x*W,lm[idx[5]].y*H]))
        he = np.linalg.norm(np.array([lm[idx[0]].x*W,lm[idx[0]].y*H]) -
                            np.array([lm[idx[3]].x*W,lm[idx[3]].y*H]))
        return v / (he + 1e-6)

    el   = _ear([33,159,158,133,153,145])
    er   = _ear([362,386,385,263,380,374])
    lew  = np.linalg.norm(np.array([lm[33].x,lm[33].y]) - np.array([lm[133].x,lm[133].y]))
    rew  = np.linalg.norm(np.array([lm[362].x,lm[362].y]) - np.array([lm[263].x,lm[263].y]))
    asym = abs(np.linalg.norm(lc-nt)-np.linalg.norm(rc-nt)) / (fw+1e-6)
    yaw  = (nt[0] - (lc[0]+rc[0])/2) / (fw+1e-6)

    return {"nose": nt, "face_width": fw, "fisheye_ratio": nw/(fw+1e-6),
            "eye_ratio": lew/(rew+1e-6), "ear_left": el, "ear_right": er,
            "asymmetry": asym, "bbox_size": bbox_size, "yaw_estimate": yaw,
            "all_landmarks": lm}

def detect_blinks(sess, ear_l, ear_r):
    """
    FIX #2: Blink state is now properly initialized in app.py reset_session_data(),
    so this function won't suffer from persistent state across sessions.
    """
    sess.setdefault("blink_state", "open")
    sess.setdefault("blink_cnt",   0)
    sess.setdefault("blink_frm",   0)
    ear = (ear_l + ear_r) / 2.0
    if sess["blink_state"] == "open":
        if ear < 0.18: sess["blink_state"]="closing"; sess["blink_frm"]=1
    else:
        sess["blink_frm"] += 1
        if ear >= 0.18:
            if 1 <= sess["blink_frm"] <= 10: sess["blink_cnt"] += 1
            sess["blink_state"]="open"; sess["blink_frm"]=0
    return {"count": sess["blink_cnt"]}

def detect_micro_movements(sess, physics):
    sess.setdefault("micro_h",  deque(maxlen=20))
    sess.setdefault("micro_d",  deque(maxlen=15))
    lm = physics.get("all_landmarks")
    if not lm:
        return {"has_micro": False, "consistency": 0.0, "raw_dets": 0}
    nt = physics["nose"]
    le = np.array([(lm[33].x+lm[133].x)/2, (lm[33].y+lm[133].y)/2])
    re = np.array([(lm[362].x+lm[263].x)/2,(lm[362].y+lm[263].y)/2])
    mc = np.array([(lm[61].x+lm[291].x)/2, (lm[61].y+lm[291].y)/2])
    sess["micro_h"].append({"n":nt,"le":le,"re":re,"m":mc})
    if len(sess["micro_h"]) < Config.MICRO_FRAMES_MIN:
        return {"has_micro": False, "consistency": 0.0, "raw_dets": 0}
    N  = np.array([h["n"]  for h in sess["micro_h"]])
    LE = np.array([h["le"] for h in sess["micro_h"]])
    RE = np.array([h["re"] for h in sess["micro_h"]])
    M  = np.array([h["m"]  for h in sess["micro_h"]])
    dets = []
    if Config.MICRO_VAR_LO < np.var(np.diff(N[:,1])) < 0.026:
        dets.append("breath")
    all_p = np.concatenate([N,LE,RE,M])
    mv = np.var(np.diff(all_p, axis=0))
    if Config.MICRO_VAR_LO < mv < Config.MICRO_VAR_HI:
        dets.append("tremor")
    ec = (LE+RE)/2.0
    if len(ec)>3 and np.sum(np.linalg.norm(np.diff(ec,axis=0),axis=1)>0.0003)>=1:
        dets.append("saccade")
    fc_pt = (N+M)/2.0
    if 0.00003 < np.var(np.diff(fc_pt,axis=0)) < 0.016:
        dets.append("nat_var")
    ov = np.var(np.diff(N,axis=0))
    ms2= np.linalg.norm(np.mean(np.diff(N,axis=0),axis=0))
    if 0.00008 < ov < 0.015 and ms2 > 0.00008:
        dets.append("movement")
    sess["micro_d"].append(bool(dets))
    cons = (float(np.mean(list(sess["micro_d"])))
            if len(sess["micro_d"]) >= Config.MICRO_FRAMES_MIN else 0.0)
    return {"has_micro": cons >= Config.MICRO_CONSISTENCY and bool(dets),
            "consistency": cons, "raw_dets": len(dets)}

def detect_biological_motion(sess, physics):
    sess.setdefault("bio_h", deque(maxlen=12))
    sess["bio_h"].append(physics["nose"])
    if len(sess["bio_h"]) < 4:
        return False
    pts = np.array(sess["bio_h"])
    vel = np.linalg.norm(np.diff(pts,axis=0),axis=1)
    acc = np.diff(vel)
    return float(np.std(vel)) > 0.00020 and float(np.std(acc)) > 0.00012

def analyze_motion_state(sess, physics):
    sess.setdefault("phys_h",  deque(maxlen=15))
    sess.setdefault("tot_d",   0.0)
    sess.setdefault("mot_det", False)
    sess["phys_h"].append(physics)
    runtime = get_runtime_profile(sess)
    required_frames = int(runtime["required_frames"])
    if len(sess["phys_h"]) > 1:
        d = np.linalg.norm(physics["nose"] - sess["phys_h"][-2]["nose"])
        sess["tot_d"] += d
        if d > Config.MIN_MOTION_THR: sess["mot_det"] = True
    # OLD:
    # if len(sess["phys_h"]) < Config.REQUIRED_FRAMES:
    if len(sess["phys_h"]) < required_frames:
        return {"has_motion": sess["mot_det"], "sufficient": False, "disp": sess["tot_d"]}
    s = sess["phys_h"][0]; e = sess["phys_h"][-1]
    nm = np.linalg.norm(e["nose"]-s["nose"])
    return {"has_motion": nm>Config.MIN_MOTION_THR or sess["mot_det"],
            "sufficient": True, "disp": nm, "start": s, "end": e}

def detect_3d_geometry(sess, ms, is_dist):
    empty = {"rot": False, "zoom": False, "yaw": 0.0, "par": 0.0,
             "fish": 0.0, "strong": False}
    if not ms["sufficient"]: return empty
    s = ms["start"]; e = ms["end"]
    par  = abs(e["eye_ratio"] - s["eye_ratio"])
    rot  = par >= Config.PARALLAX_THR
    yaw  = abs(e["yaw_estimate"] - s["yaw_estimate"])
    if yaw >= Config.YAW_THR: rot = True
    adelta = max(abs(h["asymmetry"]-s["asymmetry"]) for h in sess["phys_h"])
    if adelta >= Config.ASYM_THR: rot = True
    fish = abs(e["fisheye_ratio"] - s["fisheye_ratio"])
    zoom = fish >= Config.FISHEYE_THR or (is_dist and fish >= Config.FISHEYE_THR*0.6)
    strong = (par > Config.STRONG_3D_THR or yaw > Config.YAW_THR*1.5
              or fish > Config.FISHEYE_THR*2)
    return {"rot": rot, "zoom": zoom, "yaw": yaw, "par": par, "fish": fish, "strong": strong}

def detect_linearity(sess, ms):
    e = {"linear": False, "is_3d": False, "corr": 0.0, "err": 0.0}
    if not ms["sufficient"]: return e
    hist = list(sess["phys_h"])
    fws  = [h["face_width"] for h in hist]
    nws  = [np.linalg.norm(np.array([h["all_landmarks"][49].x, h["all_landmarks"][49].y]) -
                           np.array([h["all_landmarks"][279].x,h["all_landmarks"][279].y]))
            for h in hist]
    if len(fws) < max(5, Config.REQUIRED_FRAMES-1): return e
    fw = np.array(fws); nw = np.array(nws)
    sl, ic = np.polyfit(fw, nw, 1)
    err    = float(np.std(nw - (sl*fw+ic)))
    corr   = float(np.corrcoef(fw,nw)[0,1])
    return {"linear": corr>Config.LINEARITY_CORR and err<Config.LINEARITY_ERR_MAX,
            "is_3d": err>0.0006, "corr": corr, "err": err}

def _rigid(sess, p):
    sess.setdefault("rig_h", deque(maxlen=8))
    lm = p["all_landmarks"]
    le = np.array([lm[33].x,lm[33].y]); re = np.array([lm[263].x,lm[263].y])
    ns = np.array([lm[1].x,lm[1].y]);   mo = np.array([lm[13].x,lm[13].y])
    ed = np.linalg.norm(le-re)
    sess["rig_h"].append((np.linalg.norm(ns-le)/(ed+1e-6),
                          np.linalg.norm(mo-ns)/(ed+1e-6)))
    if len(sess["rig_h"]) < 6: return False
    return np.var(np.array(sess["rig_h"]),axis=0).mean() < 0.00002

def _affine(sess, p):
    lm  = p["all_landmarks"]
    idx = [33,263,1,61,291,199,234,454]
    cur = np.array([[lm[i].x,lm[i].y] for i in idx], dtype=np.float32)
    if "aff_pr" not in sess:
        sess["aff_pr"] = cur; sess.setdefault("aff_h", deque(maxlen=8)); return False
    pr = sess["aff_pr"]; sess["aff_pr"] = cur
    M, _ = cv2.estimateAffinePartial2D(pr, cur, method=cv2.LMEDS)
    if M is None: sess["aff_h"].append(False); return False
    pred = cv2.transform(pr[None,:,:], M)[0]
    ok   = (float(np.mean(np.linalg.norm(cur-pr,axis=1)))>0.004 and
            float(np.mean(np.linalg.norm(pred-cur,axis=1)))<0.0015)
    sess["aff_h"].append(ok)
    return float(np.mean(sess["aff_h"])) >= 0.70 if len(sess["aff_h"])>=5 else False

def _planar(sess, p):
    sess.setdefault("pln_h", deque(maxlen=6))
    lm = p["all_landmarks"]
    ns = np.array([lm[1].x,lm[1].y]); le = np.array([lm[234].x,lm[234].y]); re = np.array([lm[454].x,lm[454].y])
    fw = np.linalg.norm(le-re)
    sess["pln_h"].append(np.linalg.norm(ns-(le+re)/2)/(fw+1e-6))
    return np.std(np.array(sess["pln_h"]))<0.0015 if len(sess["pln_h"])>=5 else False

def _translation(sess, p):
    sess.setdefault("trn_h", deque(maxlen=6))
    lm = p["all_landmarks"]
    ns = np.array([lm[1].x,lm[1].y])
    sess["trn_h"].append([np.linalg.norm(np.array([lm[33].x,lm[33].y])-ns),
                          np.linalg.norm(np.array([lm[263].x,lm[263].y])-ns),
                          np.linalg.norm(np.array([lm[152].x,lm[152].y])-ns)])
    if len(sess["trn_h"]) < 5: return False
    h = np.array(sess["trn_h"]); n = h/(h.mean(axis=1,keepdims=True)+1e-6)
    return np.var(n) < 0.0005

def _zoom_photo(sess, p, meta):
    """
    FIX #2, #6: Adjusted zoom detection thresholds to prevent false positives
    from normal user movements like leaning back or slight head tilts.
    New thresholds:
    - ZOOM_SC_CHANGE: 0.25 (was 0.18) - require 25% face size change
    - ZOOM_SC_CONSIST: 0.78 (was 0.72) - require 78% monotonic direction
    - ZOOM_YAW_SPAN: 0.020 (was 0.035) - stricter yaw span
    - ZOOM_EYE_SPAN: 0.012 (was 0.016) - stricter eye ratio change
    - ZOOM_FISH_SPAN: 0.005 (was 0.007) - stricter fisheye change
    """
    sess.setdefault("zm_h", deque(maxlen=8))
    sess["zm_h"].append({"fr": float(meta.get("face_ratio",0)),
                         "y":  float(p.get("yaw_estimate",0)),
                         "e":  float(p.get("eye_ratio",0)),
                         "f":  float(p.get("fisheye_ratio",0))})
    if len(sess["zm_h"]) < 6: return False
    h = list(sess["zm_h"])
    R = np.array([x["fr"] for x in h], dtype=np.float32)
    Y = np.array([x["y"]  for x in h], dtype=np.float32)
    E = np.array([x["e"]  for x in h], dtype=np.float32)
    F = np.array([x["f"]  for x in h], dtype=np.float32)
    rsc = abs(R[-1]-R[0])/max(R[0],1e-6)
    d = np.diff(R); nz = d[np.abs(d)>1e-5]
    if nz.size < 4: return False
    sc = max(float(np.mean(nz>0)), float(np.mean(nz<0)))
    return (rsc>Config.ZOOM_SC_CHANGE and sc>Config.ZOOM_SC_CONSIST and
            float(np.max(Y)-np.min(Y))<Config.ZOOM_YAW_SPAN and
            float(np.max(E)-np.min(E))<Config.ZOOM_EYE_SPAN and
            float(np.max(F)-np.min(F))<Config.ZOOM_FISH_SPAN)

def _tex_static(sess, face_crop):
    gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    sess.setdefault("tex_h", deque(maxlen=6))
    sess["tex_h"].append(float(np.mean(np.abs(cv2.Laplacian(gray,cv2.CV_64F)))))
    return np.std(np.array(sess["tex_h"])) < 0.15 if len(sess["tex_h"])>=5 else False


def detect_camera_profile(face):
    gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)

    brightness = np.mean(gray)
    sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()

    if brightness < 60:
        return "low_light"
    elif brightness > 200:
        return "overexposed"
    elif sharpness < 50:
        return "low_quality"
    elif sharpness > 300:
        return "over_sharp"
    else:
        return "normal"
    

# ══════════════════════════════════════════════════════════════════════════════
# MiniFASNet 
# ══════════════════════════════════════════════════════════════════════════════
def check_spoof_onnx(original_frame, bbox):
    """
    FIX #7: Added proper coordinate validation and fallback handling.
    If original_frame has different dimensions than expected, validate bbox
    coordinates are correct. If bbox is out of bounds for the frame, return
    live probability 1.0 (conservative) and log the error.
    """
    if spoof_session is None or original_frame is None or original_frame.size == 0:
        return 1.0
    
    try:
        x, y, bw, bh = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
        H, W = original_frame.shape[:2]
        
        # FIX #7: Validate bbox is in original frame coordinate space
        if not (0 <= x < W and 0 <= y < H):
            logger.warning(
                f"Spoof check bbox out of bounds: bbox=({x},{y},{bw},{bh}) "
                f"but frame is {W}x{H}. Returning conservative live_prob=1.0"
            )
            return 1.0
        
        cx = x + bw//2; cy = y + bh//2
        nw = int(bw * 2.2); nh = int(bh * 2.2)
        x1 = cx - nw//2; y1 = cy - nh//2; x2 = x1 + nw; y2 = y1 + nh
        
        # Validate cropping boundaries
        if not (0 <= x1 < W and 0 <= y1 < H and x2 > 0 and y2 > 0):
            logger.warning(f"Spoof check crop out of bounds, returning live_prob=1.0")
            return 1.0
        
        # Apply safe padding
        pl = max(0, -x1)
        pt = max(0, -y1)
        pr2 = max(0, x2 - W)
        pb = max(0, y2 - H)
        
        crop = original_frame[max(0,y1):min(H,y2), max(0,x1):min(W,x2)]
        if crop.size == 0:
            logger.debug(f"Spoof check crop empty, returning live_prob=1.0")
            return 1.0
        
        if pl or pt or pr2 or pb:
            crop = cv2.copyMakeBorder(crop, pt, pb, pl, pr2, cv2.BORDER_REPLICATE)
        
        img = cv2.resize(crop, (80, 80), interpolation=cv2.INTER_LINEAR)
        img = img.astype(np.float32)
        img = np.ascontiguousarray(img.transpose(2, 0, 1))[np.newaxis]
        
        out = spoof_session.run(None, {_SPOOF_INPUT_NAME: img})[0][0]
        e = np.exp(out - out.max())
        p = e / e.sum()
        
        live_prob = float(p[1]) if len(p) > 1 else 1.0
        return live_prob
        
    except Exception as err:
        logger.warning(f"Spoof ONNX error: {err}, returning conservative 1.0")
        return 1.0

# ══════════════════════════════════════════════════════════════════════════════
# ArcFace eye alignment
# ══════════════════════════════════════════════════════════════════════════════
def align_face_for_arcface(original_frame, left_eye, right_eye, output_size=112):
    """
    FIX #8: Removed unused parameter. This function aligns a face for ArcFace
    based on eye positions in the original frame coordinate system.
    """
    try:
        lx, ly = float(left_eye[0]), float(left_eye[1])
        rx, ry = float(right_eye[0]), float(right_eye[1])
        
        dx = rx - lx
        dy = ry - ly
        angle = float(np.degrees(np.arctan2(dy, dx)))
        
        ecx = (lx + rx) * 0.5
        ecy = (ly + ry) * 0.5
        H, W = original_frame.shape[:2]
        
        M = cv2.getRotationMatrix2D((ecx, ecy), angle, 1.0)
        
        rot = cv2.warpAffine(original_frame, M, (W, H),
                             flags=cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REPLICATE)
        
        ed = float(np.hypot(dx, dy))
        cs = max(int(ed * 3.4), output_size)
        cx = int(ecx)
        cy = int(ecy + ed * 0.30)
        half = cs // 2
        x1 = cx - half
        y1 = cy - half
        x2 = cx + half
        y2 = cy + half
        
        pl = max(0, -x1)
        pt = max(0, -y1)
        pr2 = max(0, x2 - W)
        pb = max(0, y2 - H)
        crop = rot[max(0, y1):min(H, y2), max(0, x1):min(W, x2)]
        
        if crop.size == 0:
            return None
        
        if pl or pt or pr2 or pb:
            crop = cv2.copyMakeBorder(crop, pt, pb, pl, pr2, cv2.BORDER_REPLICATE)
        
        return cv2.resize(crop, (output_size, output_size), interpolation=cv2.INTER_LINEAR)
    except Exception as e:
        logger.error(f"Alignment crashed: {e}")
        return None

# ══════════════════════════════════════════════════════════════════════════════
# Liveness scorer
# ══════════════════════════════════════════════════════════════════════════════
class LivenessScorer:
    W = {
        "bio":       35, "con_micro": 30, "depth":     25,
        "rotation":  20, "parallax":  15, "any_3d":    15,
        "blink":     10, "strong_yaw":10, "strong_3d": 25,
        "any_micro": 15, "ai_bonus":  40, 
        "no_photo":  15, "no_screen":  5, "no_replay":  5,
        "photo":   -150, "screen":   -30, "replay":   -30,
        "linear":   -60, "no_depth": -20, "static":   -25,
        "rigid":   -120, "planar":  -140, "tex_st":  -130,
        "trans":   -160,
    }

    def score(self, sig):
        total = sum(self.W[k] for k,v in sig.items() if v and k in self.W)
        total = max(0, min(100, total))
        live_ev = any([sig.get("bio"), sig.get("con_micro"), sig.get("depth"),
                       sig.get("rotation"), sig.get("strong_3d"), sig.get("any_micro"), sig.get("ai_bonus")])
        photo = sig.get("photo", False)
        
        is_static = (sig.get("static") and not sig.get("con_micro")
                     and not sig.get("any_micro") and not sig.get("bio"))
                     
        if photo:
            dec = "REJECT"; total = 0
        elif is_static and not live_ev:
            dec = "REJECT"; total = min(total, 20)
        elif not live_ev and total < 20:
            dec = "REJECT"
        elif total >= Config.ACCEPT_SCORE and live_ev:
            dec = "ACCEPT"
        elif total >= Config.REVIEW_SCORE:
            dec = "REVIEW"
        else:
            dec = "REJECT"
        return {"score": total, "decision": dec, "live_ev": live_ev}

def _compute_spoof_risk(sess):
    """
    Returns 0-3. Catches AI doubt, heuristics, and perfectly flat surfaces.
    
    FIX #7: Improved AI history averaging. Now requires minimum samples
    before trusting the AI average, preventing single-frame glitches.
    """
    risk = 0

    ai_hist = list(sess.get("ai_h", []))
    
    # FIX #7: Require minimum AI history before using it for risk assessment
    if len(ai_hist) >= 2:
        avg_ai = float(np.mean(ai_hist[-4:]))
    else:
        avg_ai = 1.0  # Conservative default if insufficient history

    # Strict AI gate to protect against false spoof accusations
    if avg_ai < 0.20:
        risk += 3
    elif avg_ai < 0.50:
        risk += 2
    elif avg_ai < 0.70:
        risk += 1

    pr = sess.get("last_pr", {})
    sr = sess.get("last_sr", {})
    rr = sess.get("last_rr", {})

    if pr.get("is_photo"):
        risk += 3
    if sr.get("is_screen"):
        risk += 2
    if rr.get("is_replay"):
        risk += 2

    # --- THE PRINTED IMAGE DETECTOR ---
    surf_votes = sess.get("_spoof_surf_votes", 0)
    has_parallax = sess.get("last_parallax", True)
    
    if surf_votes >= 2 and not has_parallax:
        risk += 3  # It's a flat object!
    # ----------------------------------

    return min(risk, 3)

# ══════════════════════════════════════════════════════════════════════════════
# MAIN LIVENESS PIPELINE
# ══════════════════════════════════════════════════════════════════════════════
def check_liveness_production(face_crop, bbox_metadata, sess, original_frame=None):
    """
    Main liveness check pipeline. Returns (is_live, status_message).
    
    Fixes applied:
    - FIX #2: Zoom thresholds increased to prevent false positives
    - FIX #3: ai_h properly initialized in reset_session_data()
    - FIX #6: Proper bbox coordinate validation
    - FIX #7: Minimum AI samples before early accept
    """
    if sess.get("liveness_start") is None:
        sess["liveness_start"] = time.time()
        sess["frame_cnt"]  = 0
        sess["proc_cnt"]   = 0
        return False, "Initializing..."

    sess["frame_cnt"] = sess.get("frame_cnt",0) + 1
    elapsed = time.time() - sess["liveness_start"]
    runtime = get_runtime_profile(sess)

    # OLD:
    # if elapsed > Config.GLOBAL_TIMEOUT:
    if elapsed > float(runtime["global_timeout"]):
        return False, "Timeout - Try Again"

    effective_frame_skip = max(1, int(runtime["frame_skip"]))

    # OLD:
    # if Config.FRAME_SKIP > 1 and sess["frame_cnt"] % Config.FRAME_SKIP != 0:
    if effective_frame_skip > 1 and sess["frame_cnt"] % effective_frame_skip != 0:
        return sess.get("last_r", (False, "Processing..."))

    sess["proc_cnt"] = sess.get("proc_cnt",0) + 1

    lighting = analyze_lighting(face_crop, sess)
    ls       = sess.get("lighting_state", {})
    br       = float(ls.get("brightness", 255))

    # --- STRICT LIGHTING GATES ---
    if br < 35.0 or lighting == "very_dark":
        r = (False, "🌙 Too dark — please step into better light")
        sess["last_r"] = r
        return r
        
    if br > 230.0 or lighting in ("overexposed", "very_bright"):
        r = (False, "☀️ Too bright — please avoid harsh light")
        sess["last_r"] = r
        return r
    # ----------------------------------

    enhanced = enhance_for_lighting(face_crop, lighting)
    q_ok, q_msg = check_face_quality(enhanced, lighting, sess)
    if not q_ok:
        sess["bad_q"] = sess.get("bad_q",0)+1
        if sess["bad_q"] > 25:
            r=(False,q_msg)
            sess["last_r"]=r
            return r
    else:
        sess["bad_q"] = 0

    physics = extract_landmarks_and_physics(enhanced, bbox_metadata["size"])

    if physics is None:
        sess["noface_s"] = sess.get("noface_s",0)+1
        stk = sess["noface_s"]
        if stk >= Config.NO_FACE_FRAMES:
            r=(False,"❌ No valid face detected")
            sess["last_r"]=r
            return r
        if stk >= 4:
            for k in ["phys_h","tot_d","mot_det","micro_h","micro_d","bio_h",
                      "pln_h","trn_h","rig_h","aff_pr","aff_h","zm_h","rep_sigs",
                      "mot_h","loop_hits","ham_h","prev_sig","photo_s","screen_s",
                      "replay_s","dist_ps","phone_ps","zoom_ps","pm_s","llp_s",
                      "llr_s","llv_s","spoof_av","prev_edges","prev_scr_br",
                      "prev_rep","flicker","photo_dets"]:
                sess.pop(k, None)
        r=(False,"Align face with camera" if stk>8 else "Face lost")
        sess["last_r"]=r
        return r
    else:
        sess["noface_s"] = 0
        sess["last_physics"] = physics

    blink_r = detect_blinks(sess, physics["ear_left"], physics["ear_right"])
    micro_r = detect_micro_movements(sess, physics)
    bio_mot = detect_biological_motion(sess, physics)

    rigid_a = _rigid(sess, physics)
    aff_a   = _affine(sess, physics)
    plan_a  = _planar(sess, physics)
    tex_a   = _tex_static(sess, enhanced)
    tran_a  = _translation(sess, physics)
    zoom_a  = _zoom_photo(sess, physics, bbox_metadata)

    is_dist = bbox_metadata["face_ratio"] < Config.DIST_USER_THR

    # OLD:
    # run_heavy = (sess["proc_cnt"] % Config.SPOOF_EVERY_N == 0)
    run_heavy = (sess["proc_cnt"] % max(1, int(runtime["spoof_every_n"])) == 0)
    if run_heavy:
        # FIX #6: Ensure original_frame is properly passed
        _fr = original_frame if original_frame is not None else face_crop
        _bbox = bbox_metadata.get("bbox",(0,0,face_crop.shape[1],face_crop.shape[0]))
        
        # Only use bbox if we have the original frame; otherwise skip AI check conservatively
        if original_frame is not None:
            ai_live = check_spoof_onnx(_fr, _bbox)
        else:
            ai_live = 1.0  # Conservative: assume live if no original frame
        
        sess.setdefault("ai_h", deque(maxlen=Config.AI_HIST_LEN)).append(ai_live)
        sess["last_ai"] = ai_live

        pr  = _detect_photo(face_crop, sess)
        pre = _detect_photo(enhanced, sess)
        pr  = pr  if pr.get("score",0)  >= pre.get("score",0)  else pre
        pr["is_photo"]         = bool(pr.get("is_photo")  or pre.get("is_photo"))
        pr["indicator_count"]  = max(pr.get("indicator_count",0), pre.get("indicator_count",0))
        pr["confidence"]       = max(pr.get("confidence",0.0),    pre.get("confidence",0.0))

        rr  = _detect_replay(face_crop, sess)
        rre = _detect_replay(enhanced, sess)
        rr  = rr  if rr.get("score",0)  >= rre.get("score",0)  else rre
        rr["is_replay"] = bool(rr.get("is_replay") or rre.get("is_replay"))
        rr["score"]     = max(rr.get("score",0), rre.get("score",0))

        sr  = _detect_screen(face_crop, sess)
        sre = _detect_screen(enhanced, sess)
        sr  = sr  if sr.get("score",0)  >= sre.get("score",0)  else sre
        sr["is_screen"] = bool(sr.get("is_screen") or sre.get("is_screen"))
        sr["score"]     = max(sr.get("score",0), sre.get("score",0))

        sess["last_pr"] = pr
        sess["last_sr"] = sr
        sess["last_rr"] = rr
    else:
        ai_live = sess.get("last_ai", 1.0)
        pr  = sess.get("last_pr", {"is_photo":False,"indicator_count":0,"confidence":0,"score":0})
        sr  = sess.get("last_sr", {"is_screen":False,"score":0})
        rr  = sess.get("last_rr", {"is_replay":False,"score":0})

    ms   = analyze_motion_state(sess, physics)
    geom = detect_3d_geometry(sess, ms, is_dist)
    linr = detect_linearity(sess, ms)

    sess["last_linear"] = linr["linear"]
    sess["last_parallax"] = geom["par"] > Config.PARALLAX_THR
    
    surf_votes = sum([plan_a, rigid_a, aff_a, tran_a, tex_a, zoom_a])
    sess["_spoof_surf_votes"] = surf_votes
    
    if not ms["sufficient"]:
        r = (False, "Analyzing Face...")
        sess["last_r"]=r
        return r

    dark_mode    = lighting in ("very_dark","dark","backlit")
    lc_thr       = 0.10 if dark_mode else 0.12
    has_depth    = any([geom["par"]>Config.PARALLAX_THR, geom["yaw"]>Config.YAW_THR,
                        geom["fish"]>Config.FISHEYE_THR, geom["zoom"], geom["strong"]])

    # ── IMMEDIATE HARD REJECTS ──────────────────────────────────────────────
    ai_hist = list(sess.get("ai_h", []))
    # FIX #7: Only use AI average if we have sufficient history
    if len(ai_hist) >= 2:
        avg_ai = float(np.mean(ai_hist[-2:]))
    else:
        avg_ai = 1.0


    is_mobile = sess.get("device") == "mobile"

    ai_thr = 0.15 if is_mobile else 0.20

    if len(ai_hist) >= 2 and avg_ai < ai_thr:
        return False, f"❌ Spoof Detected by AI ({avg_ai:.2f})"


    if sr["is_screen"] or sr.get("score", 0) > (55 if is_mobile else 45):
        return (False, "❌ Spoof Screen Detected")
       

    if rr["is_replay"] or rr.get("score", 0) > (60 if is_mobile else 45):
        return (False, "❌ Spoof Video Replay Detected")


    # OLD:
    # if (linr["linear"] or surf_votes >= 2) and not sess["last_parallax"] and avg_ai < 0.85:
    surface_vote_limit = 3 if is_mobile else 2
    printed_ai_limit = 0.70 if is_mobile else 0.85
    if (linr["linear"] or surf_votes >= surface_vote_limit) and not sess["last_parallax"] and avg_ai < printed_ai_limit:
        r = (False, "❌ Spoof Printed Media (2D Plane)")
        sess["last_r"] = r
        return r
    # ────────────────────────────────────────────────────────────────────────

    has_live = (
        blink_r["count"] >= 1         or
        micro_r["consistency"] >= lc_thr or
        micro_r["raw_dets"] >= 1      or
        bio_mot
    )

    # OLD:
    # if surf_votes >= 2 or linr["linear"] or sr["is_screen"] or rr["is_replay"] or avg_ai < 0.60:
    surface_blocks_live = surf_votes >= surface_vote_limit or linr["linear"]
    if is_mobile and has_depth and avg_ai >= 0.60:
        surface_blocks_live = linr["linear"] and avg_ai < 0.65

    if surface_blocks_live or sr["is_screen"] or rr["is_replay"] or avg_ai < 0.60:
        has_live = False
        bio_mot = False
        blink_seen = False
        micro_r["consistency"] = 0.0
        micro_r["raw_dets"] = 0

    low_light = bool(ls.get("is_backlit") or lighting in ("very_dark","dark"))
    raw_photo = bool(pr.get("is_photo",False))
    sess["raw_ps"] = (sess.get("raw_ps",0)+1) if raw_photo else 0

    if low_light:
        sp_photo = (pr.get("score",0)>=78 and pr.get("indicator_count",0)>=3
                    and pr.get("confidence",0)>=0.50 and not has_live
                    and (sr.get("is_screen") or rr.get("is_replay") or surf_votes>=3))
    else:
        sp_photo = (pr.get("score",0)>=92 and pr.get("indicator_count",0)>=4
                    and pr.get("confidence",0)>=0.62)

    corroborated = (sr.get("is_screen") or rr.get("is_replay") or surf_votes >= (2 if low_light else 3))
    confirmed_photo = sp_photo or (sess.get("raw_ps",0)>=2 and corroborated and not has_live)


    is_mobile = sess.get("device") == "mobile"

    if confirmed_photo and not has_live:
        sess["photo_warning"] = True





    if confirmed_photo and not has_live:
        return False, "❌ Spoof Printed Photo Detected"


    mc_con     = micro_r["consistency"]
    has_con_mc = mc_con >= Config.MICRO_CONSISTENCY
    has_any_mc = micro_r["raw_dets"]>0 or mc_con>0.12
    blink_seen = blink_r["count"] >= 1

    ai_highly_confident = sess.get("last_ai", 1.0) > 0.88
    

    if (surf_votes >= 1 or linr["linear"]) and not (is_mobile and has_depth and avg_ai >= 0.60):
        ai_highly_confident = False

    live_anchor = (
        blink_seen          or
        bio_mot             or
        has_con_mc          or
        has_depth           or
        ai_highly_confident
    )


    if sess.get("device") == "mobile":
        if has_con_mc or has_any_mc or bio_mot or has_depth:
            live_anchor = True

    live_cues = sum([1 if blink_seen else 0, 
                     1 if has_depth else 0, 
                     1 if has_con_mc else 0, 
                     1 if bio_mot else 0,
                     1 if ai_highly_confident else 0])

    def _feat():
        f = []
        if linr["is_3d"]:              f.append("3D")
        if ai_highly_confident:        f.append("Live")
        elif has_con_mc or has_any_mc: f.append(f"Live({int(mc_con*100)}%)")
        if has_depth:                  f.append("Depth")
        if bio_mot:                    f.append("Bio")
        return "+".join(f) if f else "Verified"

    sig = {
        "bio":        bio_mot,
        "con_micro":  has_con_mc,
        "depth":      has_depth,
        "rotation":   geom["rot"],
        "parallax":   geom["par"] > Config.PARALLAX_THR,
        "any_3d":     has_depth or geom["par"]>Config.PARALLAX_THR,
        "blink":      blink_seen,
        "strong_yaw": geom["yaw"] > 0.10,
        "strong_3d":  geom["strong"],
        "any_micro":  has_any_mc,
        "ai_bonus":   ai_highly_confident,
        "no_photo":   not confirmed_photo,
        "no_screen":  not sr["is_screen"],
        "no_replay":  not rr["is_replay"],
        # "photo":      confirmed_photo,
        "photo":      confirmed_photo and not sess.get("photo_warning", False),
        "screen":     sr["is_screen"],
        "replay":     rr["is_replay"],
        "linear":     linr["linear"],
        "no_depth":   not has_depth,
        "static":     not (ms["has_motion"] or micro_r["consistency"]>0.12 or bio_mot),
        "rigid":      rigid_a,
        "planar":     plan_a,
        "tex_st":     tex_a,
        "trans":      tran_a,
    }
    scorer = LivenessScorer()
    res    = scorer.score(sig)

    mobile_angle_live = bool(
        is_mobile and
        elapsed >= 0.45 and
        live_anchor and
        not confirmed_photo and
        not sr["is_screen"] and
        not rr["is_replay"] and
        avg_ai >= 0.45 and
        (
            blink_seen or
            bio_mot or
            has_con_mc or
            has_any_mc or
            has_depth or
            geom["rot"] or
            geom["yaw"] > (Config.YAW_THR * 0.55)
        )
    )

    # ── OCCLUSION & JUNK EMBEDDING PREVENTION ───────────────────────────────
    eyes_closed = physics["ear_left"] < 0.14 and physics["ear_right"] < 0.14
    face_occluded = physics["asymmetry"] > 0.38
    
    if eyes_closed:
        r = (False, "👀 Please open your eyes clearly")
        sess["last_r"] = r
        return r
        
    # OLD:
    # if face_occluded:
    if face_occluded and not mobile_angle_live:
        r = (False, "✋ Face occluded - Please look straight")
        sess["last_r"] = r
        return r
    # ────────────────────────────────────────────────────────────────────────

    # ── EARLY ACCEPT ─────────────────────────────────────────────────────────
    # FIX #7: Require minimum AI history samples before early accept
    if (elapsed >= 1.0 and res["score"] >= Config.EARLY_ACCEPT_SCORE and
        len(ai_hist) >= Config.AI_MIN_SAMPLES_EARLY_ACCEPT):
        if live_anchor:
            if live_cues < Config.MIN_LIVE_CUES:
                r=(False,"Almost there...")
                sess["last_r"]=r
                return r
            
            _risk = _compute_spoof_risk(sess)
            sess["spoof_risk_level"] = _risk
            _strong_live = (sess.get("last_ai", 1.0) >= 0.85)
            
            if _risk >= 3 and not _strong_live:
                sess["force_new_id"] = True
            else:
                sess["force_new_id"] = False
                
            r=(True, f"✅ {_feat()} [{res['score']}]")
            sess["last_r"]=r
            return r

    # ── ACCEPT ───────────────────────────────────────────────────────────────
    # OLD:
    # Mobile relied only on the generic ACCEPT/REJECT scorer below, which could
    # keep returning Analyzing... until timeout for tilted/top/side phone angles.
    if mobile_angle_live:
        _risk = _compute_spoof_risk(sess)
        sess["spoof_risk_level"] = _risk
        _strong_live = (sess.get("last_ai", 1.0) >= 0.70 or has_depth or has_any_mc)

        if _risk >= 3 and not _strong_live:
            sess["force_new_id"] = True
        else:
            sess["force_new_id"] = False

        r=(True, f"âœ… {_feat()} [{res['score']}]")
        sess["last_r"]=r
        return r

    if res["decision"] == "ACCEPT":
        if elapsed < Config.MIN_VERIFY_TIME:
            r=(False,"Scanning...")
            sess["last_r"]=r
            return r
        if not live_anchor:
            r=(False,"Processing...")
            sess["last_r"]=r
            return r
        if live_cues < Config.MIN_LIVE_CUES:
            r=(False,"Almost there...")
            sess["last_r"]=r
            return r
            
        _risk = _compute_spoof_risk(sess)
        sess["spoof_risk_level"] = _risk
        _strong_live = (sess.get("last_ai", 1.0) >= 0.85)
        
        if _risk >= 3 and not _strong_live:
            sess["force_new_id"] = True
        else:
            sess["force_new_id"] = False
            
        r=(True, f"✅ {_feat()} [{res['score']}]")
        sess["last_r"]=r
        return r
    
    # ── REJECT ────────────────────────────────────────────────────────────────
    if res["decision"] == "REJECT":
        # OLD:
        # if not res["live_ev"] and linr["linear"]:
        if not res["live_ev"] and linr["linear"] and (not is_mobile or avg_ai < 0.60):
            return (False,"❌ 2D image detected")
        # OLD:
        # if elapsed > Config.MAX_VERIFY_TIME:
        if elapsed > float(runtime["max_verify_time"]):
            return (False,"Verification timeout")
        r=(False,f"Analyzing... [{res['score']}]")
        sess["last_r"]=r
        return r

    # ── REVIEW ────────────────────────────────────────────────────────────────
    parts = []
    if linr["is_3d"]:    parts.append("3D✅")
    if ai_highly_confident: parts.append("Live✅")
    if has_depth:         parts.append("Depth✅")
    if parts:
        r=(False, f"{' '.join(parts)} [{res['score']}]")
    else:
        r=(False, "Analyzing Face...")
    sess["last_r"]=r
    return r

def get_performance_stats(sess):
    if "liveness_start" not in sess: return {}
    el = time.time() - sess["liveness_start"]
    fc = sess.get("frame_cnt",0); pc = sess.get("proc_cnt",0)
    return {"hardware_mode": HARDWARE_MODE, "elapsed_time": el,
            "total_frames": fc, "processed_frames": pc,
            "fps": fc/el if el>0 else 0,
            "processing_fps": pc/el if el>0 else 0,
            "skip_ratio": 1-(pc/max(fc,1)),
            "frame_skip": Config.FRAME_SKIP,
            "worker_threads": WORKER_THREADS}
