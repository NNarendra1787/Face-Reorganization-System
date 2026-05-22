// // ===============================
// // REGISTER.JS (SIMPLIFIED & FAST)
// // ===============================

// let video = null;
// let canvas = null;
// let clientId = null;
// let captureInterval = null;
// let isProcessing = false;
// let shouldStopSending = false;
// let isFetching = false;

// // OLD:
// // const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);
// function getPortableDeviceType() {
//   const ua = navigator.userAgent || "";
//   const isTouchMac = navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1;
//   const isTablet =
//     /iPad|Tablet|PlayBook|Silk/i.test(ua) ||
//     (/Android/i.test(ua) && !/Mobile/i.test(ua)) ||
//     isTouchMac;
//   const isMobile =
//     /Android|webOS|iPhone|iPod|BlackBerry|IEMobile|Opera Mini|Mobile/i.test(ua);

//   if (isTablet) return "tablet";
//   if (isMobile) return "mobile";
//   return "desktop";
// }

// const deviceType = getPortableDeviceType();
// const apiDeviceType = deviceType === "desktop" ? "desktop" : "mobile";

// function getCaptureProfile() {
//   if (deviceType === "tablet") {
//     return { maxSide: 560, jpegQuality: 0.72, captureIntervalMs: 140 };
//   }
//   if (deviceType === "mobile") {
//     // return { maxSide: 480, jpegQuality: 0.65, captureIntervalMs: 140 };
//     return { maxSide: 480, jpegQuality: 0.75, captureIntervalMs: 100 };
//   }
//   return { maxSide: 720, jpegQuality: 0.82, captureIntervalMs: 120 };
// }

// const captureProfile = getCaptureProfile();
// // ---------- HELPERS ----------
// function generateClientId() {
//   return "client_" + Math.random().toString(36).slice(2) + Date.now();
// }

// function updateStatus(text) {
//   const el = document.getElementById("statusText");
//   if (el) el.textContent = text;
// }

// function showSpinner(show) {
//   const sp = document.getElementById("spinner");
//   if (sp) sp.style.display = show ? "block" : "none";
// }

// function showButtons() {
//   const bg = document.getElementById("buttonGroup");
//   if (bg) bg.style.display = "grid";
// }

// function hideButtons() {
//   const bg = document.getElementById("buttonGroup");
//   if (bg) bg.style.display = "none";
// }

// function displayFaceId(faceId) {
//   const v = document.getElementById("faceIdValue");
//   const d = document.getElementById("faceIdDisplay");
//   if (v) v.textContent = faceId;
//   if (d) d.classList.add("show");
// }

// function configureCaptureCanvas() {
//   if (!canvas || !video) return;

//   // OLD:
//   // const sourceWidth = video.videoWidth || 640;
//   // const sourceHeight = video.videoHeight || 480;
//   // const maxSide = 720;
//   // const scale = Math.min(1, maxSide / Math.max(sourceWidth, sourceHeight));
//   const sourceWidth = video.videoWidth || 640;
//   const sourceHeight = video.videoHeight || 480;
//   const maxSide = captureProfile.maxSide;
//   const scale = Math.min(1, maxSide / Math.max(sourceWidth, sourceHeight));

//   canvas.width = Math.max(1, Math.round(sourceWidth * scale));
//   canvas.height = Math.max(1, Math.round(sourceHeight * scale));
// }

// // ---------- CAMERA ----------
// function stopCamera() {
//   if (video && video.srcObject) {
//     video.srcObject.getTracks().forEach((t) => t.stop());
//     video.srcObject = null;
//   }
// }

// function stopSending() {
//   shouldStopSending = true;
//   if (captureInterval) {
//     clearInterval(captureInterval);
//     captureInterval = null;
//   }
//   stopCamera();
//   showSpinner(false);
// }

// // ---------- INIT ----------
// async function initCamera() {
//   try {
//     hideButtons();
//     shouldStopSending = false;
//     isProcessing = false;

// 	    canvas = document.createElement("canvas");
// 	    // OLD:
// 	    // canvas.width = 640;
// 	    // canvas.height = 480;
// 	    canvas.width = 640;
// 	    canvas.height = 480;

//     // video.onloadedmetadata = () => {
//     //   canvas.width = video.videoWidth;
//     //   canvas.height = video.videoHeight;

//     //   updateStatus("📷 Look at camera & blink");
//     //   setTimeout(startCapturing, 300);
//     // }

//     clientId = generateClientId();
//     updateStatus("🔄 Initializing...");

//     // Init register session
//     await fetch("/faceapi/api/init_register", {
//       method: "POST",
//       headers: { "Content-Type": "application/json" },
//       body: JSON.stringify({ client_id: clientId }),
//     });

//     const stream = await navigator.mediaDevices.getUserMedia({
//       // video: { width: 640, height: 480, facingMode: "user" },
//       video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 24, max: 30 } },
//       audio: false,
//     });

// 	    video = document.getElementById("video");
// 	    video.srcObject = stream;

// 	    video.onloadedmetadata = () => {
// 	      configureCaptureCanvas();
// 	      updateStatus("📷 Look at camera & blink");
// 	      setTimeout(startCapturing, 300);
// 	    };
//   } catch (err) {
//     console.error(err);
//     updateStatus("❌ Camera error");
//     showButtons();
//   }
// }

// // ---------- CORE LOOP ----------
// function startCapturing() {
//   if (isProcessing) return;
//   isProcessing = true;
//   showSpinner(true);

//   captureInterval = setInterval(async () => {
//     if (shouldStopSending || isFetching) return;
//     if (!video || !video.srcObject) return;

//     try {
//       isFetching = true;

//       if (
//         video.readyState !== 4 ||
//         video.videoWidth === 0 ||
//         video.videoHeight === 0
//       ) {
//         return;
//       }

//       const ctx = canvas.getContext("2d");
//       // ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
//       ctx.drawImage(video, 0, 0, video.videoWidth, video.videoHeight, 0, 0, canvas.width, canvas.height);
//       // OLD:
//       // const frame = canvas.toDataURL("image/jpeg", 0.9);
//       const frame = canvas.toDataURL("image/jpeg", captureProfile.jpegQuality);

//       const res = await fetch("/faceapi/api/process_frame", {
//         method: "POST",
//         headers: { "Content-Type": "application/json" },
//         // body: JSON.stringify({
//         //   client_id: clientId,
//         //   frame: frame,
//         // }),

// 	        // OLD:
// 	        // body: JSON.stringify({
// 	        //   client_id: clientId,
// 	        //   frame: frame,
// 	        //   device: isMobile ? "mobile" : "desktop",
// 	        // }),
// 	        body: JSON.stringify({
// 	          client_id: clientId,
// 	          frame: frame,
// 	          device: apiDeviceType,
// 	        }),
// 	      });

// 	      const data = await res.json();

//       // ✅ FINAL RESPONSE → STOP EVERYTHING
//       if (data.stop_sending === true || data.final === true) {
//         stopSending();
//         handleFinalResponse(data);
//         return;
//       }

//       // ✅ NORMAL STATUS UPDATES
// 	      // OLD:
// 	      // if (data.status) {
// 	      //   updateStatus(data.status);
// 	      // }
// 	      if (data.status) {
// 	        updateStatus(data.status);
// 	      } else if (data.message) {
// 	        updateStatus(data.message);
// 	      }
// 	    } catch (e) {
// 	      console.error("Frame error:", e);
// 	    } finally {
//       isFetching = false;
//     }
//   // OLD:
//   // }, 120); // FAST UX
//   }, captureProfile.captureIntervalMs);
// }

// // ---------- FINAL RESULT ----------
// function handleFinalResponse(result) {
//   isProcessing = false;
//   showSpinner(false);
//   const finalMsg = result.error || result.message;

//   // DUPLICATE USER
//   if (result.duplicate === true) {
//     updateStatus("⚠️ User already registered");
//     displayFaceId(result.face_id);
//     showButtons();
//     return;
//   }

// 	  // OLD:
// 	  // if (result.success === true && result.face_id) {
// 	  //   updateStatus("✅ Registration successful");
// 	  //   displayFaceId(result.face_id);
// 	  //   showButtons();
// 	  //   return;
// 	  // }
// 	  if ((result.message || "").toLowerCase().includes("already exists")) {
// 	    updateStatus("⚠️ User already exists");
// 	    displayFaceId(result.face_id || "");
// 	    showButtons();
// 	    return;
// 	  }

// 	  // SUCCESS
// 	  if (result.success === true && result.face_id) {
// 	    updateStatus("✅ Registration successful");
// 	    displayFaceId(result.face_id);
// 	    showButtons();
//     return;
//   }

//   if (finalMsg) {
//     updateStatus("❌ " + finalMsg);
//     showButtons();
//     return;
//   }

//   // FALLBACK
//   updateStatus("❌ Registration failed");
//   showButtons();
// }

// // ---------- PAGE LOAD ----------
// window.onload = () => {
//   setTimeout(initCamera, 300);

//   // keep-alive (Render)
//   setInterval(() => {
//     fetch("/faceapi/api/keep_alive").catch(() => {});
//   }, 240000);
// };

// window.onbeforeunload = () => {
//   stopSending();
// };

// ===============================
// REGISTER.JS (SIMPLIFIED & FAST)
// ===============================

// let video = null;
// let canvas = null;
// let clientId = null;
// let captureInterval = null;
// let isProcessing = false;
// let shouldStopSending = false;
// let isFetching = false;

// // OLD:
// // const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);
// function getPortableDeviceType() {
//   const ua = navigator.userAgent || "";
//   const isTouchMac = navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1;
//   const isTablet =
//     /iPad|Tablet|PlayBook|Silk/i.test(ua) ||
//     (/Android/i.test(ua) && !/Mobile/i.test(ua)) ||
//     isTouchMac;
//   const isMobile =
//     /Android|webOS|iPhone|iPod|BlackBerry|IEMobile|Opera Mini|Mobile/i.test(ua);

//   if (isTablet) return "tablet";
//   if (isMobile) return "mobile";
//   return "desktop";
// }

// const deviceType = getPortableDeviceType();
// const apiDeviceType = deviceType === "desktop" ? "desktop" : "mobile";

// function getCaptureProfile() {
//   if (deviceType === "tablet") {
//     return { maxSide: 560, jpegQuality: 0.72, captureIntervalMs: 140 };
//   }
//   if (deviceType === "mobile") {
//     // return { maxSide: 480, jpegQuality: 0.65, captureIntervalMs: 140 };
//     return { maxSide: 480, jpegQuality: 0.75, captureIntervalMs: 120 };
//   }
//   return { maxSide: 720, jpegQuality: 0.75, captureIntervalMs: 120 };
// }

// const captureProfile = getCaptureProfile();
// // ---------- HELPERS ----------
// function generateClientId() {
//   return "client_" + Math.random().toString(36).slice(2) + Date.now();
// }

// function updateStatus(text) {
//   const el = document.getElementById("statusText");
//   if (el) el.textContent = text;
// }

// function showSpinner(show) {
//   const sp = document.getElementById("spinner");
//   if (sp) sp.style.display = show ? "block" : "none";
// }

// function showButtons() {
//   const bg = document.getElementById("buttonGroup");
//   if (bg) bg.style.display = "grid";
// }

// function hideButtons() {
//   const bg = document.getElementById("buttonGroup");
//   if (bg) bg.style.display = "none";
// }

// function displayFaceId(faceId) {
//   const v = document.getElementById("faceIdValue");
//   const d = document.getElementById("faceIdDisplay");
//   if (v) v.textContent = faceId;
//   if (d) d.classList.add("show");
// }

// function configureCaptureCanvas() {
//   if (!canvas || !video) return;

//   // OLD:
//   // const sourceWidth = video.videoWidth || 640;
//   // const sourceHeight = video.videoHeight || 480;
//   // const maxSide = 720;
//   // const scale = Math.min(1, maxSide / Math.max(sourceWidth, sourceHeight));
//   const sourceWidth = video.videoWidth || 640;
//   const sourceHeight = video.videoHeight || 480;
//   const maxSide = captureProfile.maxSide;
//   const scale = Math.min(1, maxSide / Math.max(sourceWidth, sourceHeight));

//   canvas.width = Math.max(1, Math.round(sourceWidth * scale));
//   canvas.height = Math.max(1, Math.round(sourceHeight * scale));
// }

// // ---------- CAMERA ----------
// function stopCamera() {
//   if (video && video.srcObject) {
//     video.srcObject.getTracks().forEach((t) => t.stop());
//     video.srcObject = null;
//   }
// }

// function stopSending() {
//   shouldStopSending = true;
//   if (captureInterval) {
//     clearInterval(captureInterval);
//     captureInterval = null;
//   }
//   stopCamera();
//   showSpinner(false);
// }

// // ---------- INIT ----------
// async function initCamera() {
//   try {
//     hideButtons();
//     shouldStopSending = false;
//     isProcessing = false;

// 	    canvas = document.createElement("canvas");
// 	    // OLD:
// 	    // canvas.width = 640;
// 	    // canvas.height = 480;
// 	    canvas.width = 640;
// 	    canvas.height = 480;

//     // video.onloadedmetadata = () => {
//     //   canvas.width = video.videoWidth;
//     //   canvas.height = video.videoHeight;

//     //   updateStatus("📷 Look at camera & blink");
//     //   setTimeout(startCapturing, 300);
//     // }

//     clientId = generateClientId();
//     updateStatus("🔄 Initializing...");

//     // Init register session
//     await fetch("/faceapi/api/init_register", {
//       method: "POST",
//       headers: { "Content-Type": "application/json" },
//       body: JSON.stringify({ client_id: clientId }),
//     });

//     const stream = await navigator.mediaDevices.getUserMedia({
//       // video: { width: 640, height: 480, facingMode: "user" },
//       video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 24, max: 30 } },
//       audio: false,
//     });

// 	    video = document.getElementById("video");
// 	    video.srcObject = stream;

// 	    video.onloadedmetadata = () => {
// 	      configureCaptureCanvas();
// 	      updateStatus("📷 Look at camera & blink");
// 	      setTimeout(startCapturing, 300);
// 	    };
//   } catch (err) {
//     console.error(err);
//     updateStatus("❌ Camera error");
//     showButtons();
//   }
// }

// // ---------- CORE LOOP ----------
// function startCapturing() {
//   if (isProcessing) return;
//   isProcessing = true;
//   showSpinner(true);

//   captureInterval = setInterval(async () => {
//     if (shouldStopSending || isFetching) return;
//     if (!video || !video.srcObject) return;

//     try {
//       isFetching = true;

//       if (
//         video.readyState !== 4 ||
//         video.videoWidth === 0 ||
//         video.videoHeight === 0
//       ) {
//         return;
//       }

//       const ctx = canvas.getContext("2d");
//       // ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
//       ctx.drawImage(video, 0, 0, video.videoWidth, video.videoHeight, 0, 0, canvas.width, canvas.height);
//       // OLD:
//       // const frame = canvas.toDataURL("image/jpeg", 0.9);
//       const frame = canvas.toDataURL("image/jpeg", captureProfile.jpegQuality);

//       const res = await fetch("/faceapi/api/process_frame", {
//         method: "POST",
//         headers: { "Content-Type": "application/json" },
//         // body: JSON.stringify({
//         //   client_id: clientId,
//         //   frame: frame,
//         // }),

// 	        // OLD:
// 	        // body: JSON.stringify({
// 	        //   client_id: clientId,
// 	        //   frame: frame,
// 	        //   device: isMobile ? "mobile" : "desktop",
// 	        // }),
// 	        body: JSON.stringify({
// 	          client_id: clientId,
// 	          frame: frame,
// 	          device: apiDeviceType,
// 	        }),
// 	      });

// 	      const data = await res.json();

//       // ✅ FINAL RESPONSE → STOP EVERYTHING
//       if (data.stop_sending === true || data.final === true) {
//         stopSending();
//         handleFinalResponse(data);
//         return;
//       }

//       // ✅ NORMAL STATUS UPDATES
// 	      // OLD:
// 	      // if (data.status) {
// 	      //   updateStatus(data.status);
// 	      // }
// 	      if (data.status) {
// 	        updateStatus(data.status);
// 	      } else if (data.message) {
// 	        updateStatus(data.message);
// 	      }
// 	    } catch (e) {
// 	      console.error("Frame error:", e);
// 	    } finally {
//       isFetching = false;
//     }
//   // OLD:
//   // }, 120); // FAST UX
//   }, captureProfile.captureIntervalMs);
// }

// // ---------- FINAL RESULT ----------
// function handleFinalResponse(result) {
//   isProcessing = false;
//   showSpinner(false);
//   const finalMsg = result.error || result.message;

//   // DUPLICATE USER
//   if (result.duplicate === true) {
//     updateStatus("⚠️ User already registered");
//     displayFaceId(result.face_id);
//     showButtons();
//     return;
//   }

// 	  // OLD:
// 	  // if (result.success === true && result.face_id) {
// 	  //   updateStatus("✅ Registration successful");
// 	  //   displayFaceId(result.face_id);
// 	  //   showButtons();
// 	  //   return;
// 	  // }
// 	  if ((result.message || "").toLowerCase().includes("already exists")) {
// 	    updateStatus("⚠️ User already exists");
// 	    displayFaceId(result.face_id || "");
// 	    showButtons();
// 	    return;
// 	  }

// 	  // SUCCESS
// 	  if (result.success === true && result.face_id) {
// 	    updateStatus("✅ Registration successful");
// 	    displayFaceId(result.face_id);
// 	    showButtons();
//     return;
//   }

//   if (finalMsg) {
//     updateStatus("❌ " + finalMsg);
//     showButtons();
//     return;
//   }

//   // FALLBACK
//   updateStatus("❌ Registration failed");
//   showButtons();
// }

// // ---------- PAGE LOAD ----------
// window.onload = () => {
//   setTimeout(initCamera, 300);

//   // keep-alive (Render)
//   setInterval(() => {
//     fetch("/faceapi/api/keep_alive").catch(() => {});
//   }, 240000);
// };

// window.onbeforeunload = () => {
//   stopSending();
// };





// ===============================
// REGISTER.JS (SIMPLIFIED & FAST)
// ===============================

let video = null;
let canvas = null;
let clientId = null;
let captureInterval = null;
let isProcessing = false;
let shouldStopSending = false;
let isFetching = false;

// OLD:
// const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);
function getPortableDeviceType() {
  const ua = navigator.userAgent || "";
  const isTouchMac =
    navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1;
  const isTablet =
    /iPad|Tablet|PlayBook|Silk/i.test(ua) ||
    (/Android/i.test(ua) && !/Mobile/i.test(ua)) ||
    isTouchMac;
  const isMobile =
    /Android|webOS|iPhone|iPod|BlackBerry|IEMobile|Opera Mini|Mobile/i.test(ua);

  if (isTablet) return "tablet";
  if (isMobile) return "mobile";
  return "desktop";
}

const deviceType = getPortableDeviceType();
const apiDeviceType = deviceType === "desktop" ? "desktop" : "mobile";

function getCaptureProfile() {
  if (deviceType === "tablet") {
    return { maxSide: 560, jpegQuality: 0.72, captureIntervalMs: 140 };
  }
  if (deviceType === "mobile") {
    // return { maxSide: 480, jpegQuality: 0.65, captureIntervalMs: 140 };
    // return { maxSide: 640, jpegQuality: 0.82, captureIntervalMs: 220 };
    return { maxSide: 640, jpegQuality: 0.82, captureIntervalMs: 160 };
  }
  return { maxSide: 720, jpegQuality: 0.75, captureIntervalMs: 120 };
}

const captureProfile = getCaptureProfile();
// ---------- HELPERS ----------
function generateClientId() {
  return "client_" + Math.random().toString(36).slice(2) + Date.now();
}

function updateStatus(text) {
  const el = document.getElementById("statusText");
  if (el) el.textContent = text;
}

function showSpinner(show) {
  const sp = document.getElementById("spinner");
  if (sp) sp.style.display = show ? "block" : "none";
}

function showButtons() {
  const bg = document.getElementById("buttonGroup");
  if (bg) bg.style.display = "grid";
}

function hideButtons() {
  const bg = document.getElementById("buttonGroup");
  if (bg) bg.style.display = "none";
}

// OLD:
// function displayFaceId(faceId) {
//   const v = document.getElementById("faceIdValue");
//   const d = document.getElementById("faceIdDisplay");
//   if (v) v.textContent = faceId;
//   if (d) d.classList.add("show");
// }

function displayFaceId(faceId){

  console.log("DISPLAYING FACE ID:", faceId);

  const v = document.getElementById("faceIdValue");
  const d = document.getElementById("faceIdDisplay");

  console.log("faceIdValue:", v);
  console.log("faceIdDisplay:", d);

  if (v) {
    v.textContent = faceId;
  }

  if (d) {
    d.classList.add("show");
    d.style.display = "block";
  }
}

function configureCaptureCanvas() {
  if (!canvas || !video) return;

  // OLD:
  // const sourceWidth = video.videoWidth || 640;
  // const sourceHeight = video.videoHeight || 480;
  // const maxSide = 720;
  // const scale = Math.min(1, maxSide / Math.max(sourceWidth, sourceHeight));
  const sourceWidth = video.videoWidth || 640;
  const sourceHeight = video.videoHeight || 480;
  const maxSide = captureProfile.maxSide;
  const scale = Math.min(1, maxSide / Math.max(sourceWidth, sourceHeight));

  canvas.width = Math.max(1, Math.round(sourceWidth * scale));
  canvas.height = Math.max(1, Math.round(sourceHeight * scale));
}

// ---------- CAMERA ----------
function stopCamera() {
  if (video && video.srcObject) {
    video.srcObject.getTracks().forEach((t) => t.stop());
    video.srcObject = null;
  }
}

function stopSending() {
  shouldStopSending = true;
  if (captureInterval) {
    clearInterval(captureInterval);
    captureInterval = null;
  }
  stopCamera();
  showSpinner(false);
}

// ---------- INIT ----------
async function initCamera() {
  try {
    hideButtons();
    shouldStopSending = false;
    isProcessing = false;

    canvas = document.createElement("canvas");
    // OLD:
    // canvas.width = 640;
    // canvas.height = 480;
    canvas.width = 640;
    canvas.height = 480;

    // video.onloadedmetadata = () => {
    //   canvas.width = video.videoWidth;
    //   canvas.height = video.videoHeight;

    //   updateStatus("📷 Look at camera & blink");
    //   setTimeout(startCapturing, 300);
    // }

    clientId = generateClientId();
    updateStatus("🔄 Initializing...");

    // Init register session
    await fetch("/faceapi/api/init_register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ client_id: clientId }),
    });

    const stream = await navigator.mediaDevices.getUserMedia({
      // video: { width: 640, height: 480, facingMode: "user" },
      video: {
        facingMode: "user",
        width: { ideal: 640 },
        height: { ideal: 480 },
        frameRate: { ideal: 24, max: 30 },
      },
      audio: false,
    });

    const track = stream.getVideoTracks()[0];

    try {
      const capabilities = track.getCapabilities();
      const advanced = [];

      // if (capabilities.facingMode) {
      if (capabilities.focusMode) {
        advanced.push({ focusMode: "continuous" });
      }
      if (capabilities.exposureMode) {
        advanced.push({ exposureMode: "continuous" });
      }

      if (advanced.length > 0) {
        await track.applyConstraints({ advanced });
        console.log("Applied advanced constraints:", advanced);
      }
    } catch (error) {
      console.error("Camera stabilization not supported:", error);
    }

    video = document.getElementById("video");
    video.srcObject = stream;

    video.onloadedmetadata = () => {
      configureCaptureCanvas();
      updateStatus("📷 Look at camera & blink");
      setTimeout(startCapturing, 300);
    };
  } catch (err) {
    console.error(err);
    updateStatus("❌ Camera error");
    showButtons();
  }
}

// ---------- CORE LOOP ----------
function startCapturing() {
  if (isProcessing) return;
  isProcessing = true;
  showSpinner(true);

  captureInterval = setInterval(async () => {
    if (shouldStopSending || isFetching) return;
    if (!video || !video.srcObject) return;

    try {
      isFetching = true;

      if (
        video.readyState !== 4 ||
        video.videoWidth === 0 ||
        video.videoHeight === 0
      ) {
        return;
      }

      const ctx = canvas.getContext("2d");
      // ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      ctx.drawImage(
        video,
        0,
        0,
        video.videoWidth,
        video.videoHeight,
        0,
        0,
        canvas.width,
        canvas.height,
      );
      // OLD:
      // const frame = canvas.toDataURL("image/jpeg", 0.9);
      const frame = canvas.toDataURL("image/jpeg", captureProfile.jpegQuality);

      const res = await fetch("/faceapi/api/process_frame", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        // body: JSON.stringify({
        //   client_id: clientId,
        //   frame: frame,
        // }),

        // OLD:
        // body: JSON.stringify({
        //   client_id: clientId,
        //   frame: frame,
        //   device: isMobile ? "mobile" : "desktop",
        // }),
        body: JSON.stringify({
          client_id: clientId,
          frame: frame,
          device: apiDeviceType,
        }),
      });

      const data = await res.json();

      // ✅ FINAL RESPONSE → STOP EVERYTHING 
      // OLD:
      // if (data.stop_sending === true || data.final === true) {
      //   stopSending();
      //   handleFinalResponse(data);
      //   return;
      // }

      if (data.stop_sending === true || data.final === true) {

        console.log("FINAL RESULT:", data);

        shouldStopSending = true; // Stop further captures

        if (captureInterval){
          clearInterval(captureInterval);
          captureInterval = null;
        }

        // Handle UI first

        setTimeout(()=> {
          handleFinalResponse(data);

          // stop camera AFTER UI updates

          setTimeout(() => {
            stopCamera();
          }, 300);
        }, 50);

        return;
      }

      // ✅ NORMAL STATUS UPDATES
      // OLD:
      // if (data.status) {
      //   updateStatus(data.status);
      // }
      if (data.status) {
        updateStatus(data.status);
      } else if (data.message) {
        updateStatus(data.message);
      }
    } catch (e) {
      console.error("Frame error:", e);
    } finally {
      isFetching = false;
    }
    // OLD:
    // }, 120); // FAST UX
  }, captureProfile.captureIntervalMs);
}


// ------------------- Final Result -----------------
function handleFinalResponse(result) {

  console.log("FINAL RESPONSE:", result);

  isProcessing = false;
  showSpinner(false);

  const successText = typeof result.success === "string" ? result.success : "";
  const rawFinalMsg = result.error || result.message || successText || "";
  const finalMsg = String(rawFinalMsg).trim();
  const duplicateText = `${finalMsg} ${successText}`.toLowerCase();

  // ===========================================================
  // DUPLICATE / EXISTING USER
  // ===========================================================

  if (
    result.duplicate === true ||
    duplicateText.includes("already exist") ||
    duplicateText.includes("already register") ||
    duplicateText.includes("duplicate")
  ) {
    updateStatus("⚠️ User already registered");

    if (result.face_id) {
      displayFaceId(result.face_id);
    }

    showButtons();
    return;
  }

  // ===============================================================
  // SUCCESS NEW REGISTRATION
  // ===============================================================

  if (result.success === true && result.face_id) {
    updateStatus("✅ Registration successful");
    displayFaceId(result.face_id);
    showButtons();
    return;
  }

  // ================================================================
  // BACKEND ERROR / MESSAGE
  // ================================================================

  if (finalMsg) {
    updateStatus(finalMsg);
    showButtons();
    return;
  }

  // =================================================================
  // FALLBACK
  // =================================================================

  updateStatus("❌ Registration failed");
  showButtons();
}

// ---------- PAGE LOAD ----------
window.onload = () => {
  setTimeout(initCamera, 300);

  // keep-alive (Render)
  setInterval(() => {
    fetch("/faceapi/api/keep_alive").catch(() => {});
  }, 240000);
};

window.onbeforeunload = () => {
  stopSending();
};
