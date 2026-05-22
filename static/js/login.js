// let video = null,
//   canvas = null,
//   clientId = null;
// let captureInterval = null;
// let isProcessing = false;
// let isCancelling = false;
// let shouldStopSending = false;
// let consecutiveErrors = 0;
// let maxConsecutiveErrors = 5;
// // let maxConsecutiveErrors = 8;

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
//     return { maxSide: 480, jpegQuality: 0.65, captureIntervalMs: 140 };
//   }
//   return { maxSide: 720, jpegQuality: 0.78, captureIntervalMs: 180 };
// }

// const captureProfile = getCaptureProfile();

// function generateClientId() {
//   return "client_" + Math.random().toString(36).substr(2, 9) + Date.now();
// }

// function showToaster(message, type = "success") {
//   const toaster = document.getElementById("toaster");
//   toaster.textContent = message;
//   toaster.className = "toaster " + type;
//   toaster.style.display = "block";
//   setTimeout(() => {
//     toaster.style.display = "none";
//   }, 5000);
// }

// function updateStatus(text) {
//   const statusEl = document.getElementById("statusText");
//   if (statusEl) {
//     statusEl.textContent = text;
//   }
// }

// function showSpinner(show) {
//   const spinner = document.getElementById("spinner");
//   if (spinner) {
//     spinner.style.display = show ? "block" : "none";
//   }
// }

// function displayFaceId(faceId) {
//   const faceIdValue = document.getElementById("faceIdValue");
//   const faceIdDisplay = document.getElementById("faceIdDisplay");
//   if (faceIdValue) faceIdValue.textContent = faceId;
//   if (faceIdDisplay) faceIdDisplay.classList.add("show");
// }

// function showButtons() {
//   const buttonGroup = document.getElementById("buttonGroup");
//   if (buttonGroup) {
//     buttonGroup.style.display = "grid";
//   }
// }

// function hideButtons() {
//   const buttonGroup = document.getElementById("buttonGroup");
//   if (buttonGroup) {
//     buttonGroup.style.display = "none";
//   }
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

// function stopSending() {
//   shouldStopSending = true;
//   if (captureInterval) {
//     clearInterval(captureInterval);
//     captureInterval = null;
//   }
//   stopCamera();
//   showSpinner(false);
// }

// async function cancelLogin() {
//   if (isCancelling) return;
//   isCancelling = true;

//   try {
//     stopSending();
//     if (clientId) {
//       await fetch("/faceapi/api/cancel", {
//         method: "POST",
//         headers: { "Content-Type": "application/json" },
//         body: JSON.stringify({ client_id: clientId }),
//       }).catch(err => console.error("Cancel request failed:", err));
//     }
//     updateStatus("🛑 Login cancelled");
//     showToaster("Login cancelled", "info");
//     showButtons();
//   } catch (err) {
//     console.error("Cancel error:", err);
//   } finally {
//     isProcessing = false;
//     isCancelling = false;
//     consecutiveErrors = 0;
//   }
// }

// async function initCamera() {
//   try {
//     hideButtons();
//     shouldStopSending = false;
//     consecutiveErrors = 0;
	    
// 	    canvas = document.createElement("canvas");
// 	    // OLD:
// 	    // canvas.width = 640;
// 	    // canvas.height = 480;
// 	    canvas.width = 640;
// 	    canvas.height = 480;

//     clientId = generateClientId();
//     console.log("Initializing login with client_id:", clientId);

//     updateStatus("🔄 Initializing...");

//     const initRes = await fetch("/faceapi/api/init_login", {
//       method: "POST",
//       headers: { "Content-Type": "application/json" },
//       body: JSON.stringify({ client_id: clientId }),
//     });

//     if (!initRes.ok) {
//       throw new Error(`Server error: ${initRes.status}`);
//     }

//     const initData = await initRes.json();
//     console.log("Init response:", initData);

//     if (initData.error || initData.no_users) {
//       const loginContainer = document.getElementById("loginContainer");
//       const noUsersWarning = document.getElementById("noUsersWarning");
      
//       if (loginContainer) loginContainer.style.display = "none";
//       if (noUsersWarning) noUsersWarning.style.display = "block";
      
//       showToaster("No users registered. Please register first.", "error");
//       updateStatus("❌ No users registered");
//       return;
//     }

//     updateStatus("📷 Requesting camera access...");

//     const stream = await navigator.mediaDevices.getUserMedia({
//       video: {
//         width: { ideal: 640 },
//         height: { ideal: 480 },
//         facingMode: "user",
//       },
//       audio: false,
//     });

//     video = document.getElementById("video");
//     if (!video) {
//       throw new Error("Video element not found");
//     }
    
// 	    video.srcObject = stream;

// 	    video.onloadedmetadata = function () {
// 	      configureCaptureCanvas();
// 	      updateStatus("✅ Camera ready! Look at camera and blink...");
// 	      setTimeout(() => startCapturing(), 500);
// 	    };

//     video.onerror = function(err) {
//       console.error("Video element error:", err);
//       updateStatus("❌ Video error");
//       showToaster("Video playback error", "error");
//       showButtons();
//     };

//   } catch (err) {
//     console.error("Camera error:", err);
//     updateStatus("❌ Camera access denied");
//     showToaster("Camera error: " + err.message, "error");
//     showButtons();
//     stopCamera();
//   }
// }

// function startCapturing() {
//   if (isProcessing) {
//     console.log("Already processing, skipping startCapturing");
//     return;
//   }
  
//   isProcessing = true;
//   showSpinner(true);
//   consecutiveErrors = 0;

//   console.log("Starting frame capture...");

//   captureInterval = setInterval(async () => {
//     if (shouldStopSending || isCancelling) {
//       console.log("Stopping capture (shouldStopSending or isCancelling)");
//       return;
//     }
    
//     if (!video || !video.srcObject || !video.srcObject.active) {
//       console.log("Video not ready");
//       return;
//     }

//     try {
//       const ctx = canvas.getContext("2d");
//       ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
//       // OLD:
//       // const frameData = canvas.toDataURL("image/jpeg", 0.7);
//       const frameData = canvas.toDataURL("image/jpeg", captureProfile.jpegQuality);

// 	      const response = await fetch("/faceapi/api/process_frame", {
// 	        method: "POST",
// 	        headers: { "Content-Type": "application/json" },
// 	        // OLD:
// 	        // body: JSON.stringify({ frame: frameData, client_id: clientId }),
// 	        body: JSON.stringify({
// 	          frame: frameData,
// 	          client_id: clientId,
// 	          device: apiDeviceType,
// 	        }),
// 	      });

//       if (!response.ok) {
//         throw new Error(`HTTP ${response.status}`);
//       }

//       const result = await response.json();
//       consecutiveErrors = 0;

//       if (result.stop_sending === true || result.final === true || result.completed === true) {
//         console.log("Final response received:", result);
//         stopSending();
//         handleFinalResponse(result);
//         return;
//       }

//       if (result.in_progress === false) {
//         console.log("Process stopped by server:", result);
//         stopSending();
//         handleFinalResponse(result);
//         return;
//       }

// 	      // OLD:
// 	      // if (result.status) {
// 	      //   updateStatus(result.status);
// 	      // } else if (result.error) {
// 	      //   if (result.error !== "No face" && result.error !== "Bad frame" && result.error !== "Too dark" && result.error !== "Too bright") {
// 	      //     updateStatus("⚠️ " + result.error);
// 	      //   }
// 	      // } else if (result.liveness !== undefined) {
// 	      //   updateStatus(`🔄 Matching: ${result.liveness}%`);
// 	      // }
// 	      if (result.status) {
// 	        updateStatus(result.status);
// 	      } else if (result.message) {
// 	        updateStatus(result.message);
// 	      } else if (result.error) {
// 	        if (result.error !== "No face" && result.error !== "Bad frame" && result.error !== "Too dark" && result.error !== "Too bright") {
// 	          updateStatus("⚠️ " + result.error);
// 	        }
//       } else if (result.liveness !== undefined) {
//         updateStatus(`🔄 Matching: ${result.liveness}%`);
//       }

//     } catch (err) {
//       consecutiveErrors++;
//       console.error(`Capture error (${consecutiveErrors}/${maxConsecutiveErrors}):`, err);
      
//       if (consecutiveErrors >= maxConsecutiveErrors) {
//         console.error("Too many consecutive errors, stopping");
//         stopSending();
//         updateStatus("❌ Connection error");
//         showToaster("Connection error - Please try again", "error");
//         showButtons();
//       }
//     }
//   // OLD:
//   // }, 300);
//   }, captureProfile.captureIntervalMs);
// }

// function handleFinalResponse(result) {
//   console.log("Handling final response:", result);
  
//   isProcessing = false;
//   showSpinner(false);
//   const finalMsg = result.error || result.message;

//   if (result.success === true && result.face_id) {
//     displayFaceId(result.face_id);
//     showToaster("✅ Login successful!", "success");
//     updateStatus("✅ Login successful!");
//     showButtons();
//   } else if (finalMsg) {
//     const errorMsg = finalMsg;
    
//     if (errorMsg.includes("not found") || errorMsg.includes("Not found")) {
//       showToaster("❌ User not found - Please register", "error");
//       updateStatus("❌ User not found");
//     } else if (errorMsg.includes("Photo") || errorMsg.includes("photo")) {
//       showToaster("📸 Photo detected! Use live camera", "error");
//       updateStatus("📸 Photo detected - Use live camera");
//     } else if (errorMsg.includes("Timeout") || errorMsg.includes("timeout")) {
//       showToaster("⏱️ Timeout - Please try again", "error");
//       updateStatus("⏱️ Timeout - Try again");
//     } else if (errorMsg.includes("Cancelled") || errorMsg.includes("cancelled")) {
//       updateStatus("🛑 Cancelled");
//       showButtons();
//       return;
//     } else if (errorMsg.includes("No users") || result.no_users === true) {
//       const loginContainer = document.getElementById("loginContainer");
//       const noUsersWarning = document.getElementById("noUsersWarning");
      
//       if (loginContainer) loginContainer.style.display = "none";
//       if (noUsersWarning) noUsersWarning.style.display = "block";
      
//       showToaster("No users registered", "error");
//       updateStatus("❌ No users registered");
//       return;
//     } else {
//       showToaster("❌ " + errorMsg, "error");
//       updateStatus("❌ " + errorMsg);
//     }
//     showButtons();
//   } else {
//     updateStatus("❌ Unknown error");
//     showToaster("An error occurred", "error");
//     showButtons();
//   }
// }

// function stopCamera() {
//   if (video && video.srcObject) {
//     video.srcObject.getTracks().forEach((track) => track.stop());
//     video.srcObject = null;
//   }
//   if (video) {
//     video.pause();
//   }
// }

// function retryLogin() {
//   console.log("Retrying login...");
  
//   const faceIdDisplay = document.getElementById("faceIdDisplay");
//   const loginContainer = document.getElementById("loginContainer");
//   const noUsersWarning = document.getElementById("noUsersWarning");
  
//   if (faceIdDisplay) faceIdDisplay.classList.remove("show");
//   if (loginContainer) loginContainer.style.display = "block";
//   if (noUsersWarning) noUsersWarning.style.display = "none";
  
//   hideButtons();
//   stopCamera();
  
//   isProcessing = false;
//   isCancelling = false;
//   shouldStopSending = false;
//   consecutiveErrors = 0;
  
//   if (captureInterval) {
//     clearInterval(captureInterval);
//     captureInterval = null;
//   }
  
//   setTimeout(() => {
//     initCamera();
//   }, 500);
// }

// window.onload = function () {
//   console.log("Page loaded, initializing camera...");

//   // 💓 HEARTBEAT: Ping server every 4 minutes (240,000 ms) to prevent Render sleep
//   setInterval(async () => {
//     try {
//         console.log("💓 Sending keep-alive ping...");
//         await fetch("/api/keep_alive");
//     } catch (err) {
//         console.error("Keep-alive failed:", err);
//     }
//   }, 240000);

//   setTimeout(() => {
//     initCamera();
//   }, 300);
// };

// window.onbeforeunload = function () {
//   stopCamera();
//   if (captureInterval) {
//     clearInterval(captureInterval);
//   }
// };



// let video = null,
//   canvas = null,
//   clientId = null;
// let captureInterval = null;
// let isProcessing = false;
// let isCancelling = false;
// let shouldStopSending = false;
// let consecutiveErrors = 0;
// // let maxConsecutiveErrors = 5;
// let maxConsecutiveErrors = 8;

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
//     return { maxSide: 480, jpegQuality: 0.65, captureIntervalMs: 140 };
//   }
//   return { maxSide: 720, jpegQuality: 0.78, captureIntervalMs: 180 };
// }

// const captureProfile = getCaptureProfile();

// function generateClientId() {
//   return "client_" + Math.random().toString(36).substr(2, 9) + Date.now();
// }

// function showToaster(message, type = "success") {
//   const toaster = document.getElementById("toaster");
//   toaster.textContent = message;
//   toaster.className = "toaster " + type;
//   toaster.style.display = "block";
//   setTimeout(() => {
//     toaster.style.display = "none";
//   }, 5000);
// }

// function updateStatus(text) {
//   const statusEl = document.getElementById("statusText");
//   if (statusEl) {
//     statusEl.textContent = text;
//   }
// }

// function showSpinner(show) {
//   const spinner = document.getElementById("spinner");
//   if (spinner) {
//     spinner.style.display = show ? "block" : "none";
//   }
// }

// function displayFaceId(faceId) {
//   const faceIdValue = document.getElementById("faceIdValue");
//   const faceIdDisplay = document.getElementById("faceIdDisplay");
//   if (faceIdValue) faceIdValue.textContent = faceId;
//   if (faceIdDisplay) faceIdDisplay.classList.add("show");
// }

// function showButtons() {
//   const buttonGroup = document.getElementById("buttonGroup");
//   if (buttonGroup) {
//     buttonGroup.style.display = "grid";
//   }
// }

// function hideButtons() {
//   const buttonGroup = document.getElementById("buttonGroup");
//   if (buttonGroup) {
//     buttonGroup.style.display = "none";
//   }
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

// function stopSending() {
//   shouldStopSending = true;
//   if (captureInterval) {
//     clearInterval(captureInterval);
//     captureInterval = null;
//   }
//   stopCamera();
//   showSpinner(false);
// }

// async function cancelLogin() {
//   if (isCancelling) return;
//   isCancelling = true;

//   try {
//     stopSending();
//     if (clientId) {
//       await fetch("/faceapi/api/cancel", {
//         method: "POST",
//         headers: { "Content-Type": "application/json" },
//         body: JSON.stringify({ client_id: clientId }),
//       }).catch(err => console.error("Cancel request failed:", err));
//     }
//     updateStatus("🛑 Login cancelled");
//     showToaster("Login cancelled", "info");
//     showButtons();
//   } catch (err) {
//     console.error("Cancel error:", err);
//   } finally {
//     isProcessing = false;
//     isCancelling = false;
//     consecutiveErrors = 0;
//   }
// }

// async function initCamera() {
//   try {
//     hideButtons();
//     shouldStopSending = false;
//     consecutiveErrors = 0;
	    
// 	    canvas = document.createElement("canvas");
// 	    // OLD:
// 	    // canvas.width = 640;
// 	    // canvas.height = 480;
// 	    canvas.width = 640;
// 	    canvas.height = 480;

//     clientId = generateClientId();
//     console.log("Initializing login with client_id:", clientId);

//     updateStatus("🔄 Initializing...");

//     const initRes = await fetch("/faceapi/api/init_login", {
//       method: "POST",
//       headers: { "Content-Type": "application/json" },
//       body: JSON.stringify({ client_id: clientId }),
//     });

//     if (!initRes.ok) {
//       throw new Error(`Server error: ${initRes.status}`);
//     }

//     const initData = await initRes.json();
//     console.log("Init response:", initData);

//     if (initData.error || initData.no_users) {
//       const loginContainer = document.getElementById("loginContainer");
//       const noUsersWarning = document.getElementById("noUsersWarning");
      
//       if (loginContainer) loginContainer.style.display = "none";
//       if (noUsersWarning) noUsersWarning.style.display = "block";
      
//       showToaster("No users registered. Please register first.", "error");
//       updateStatus("❌ No users registered");
//       return;
//     }

//     updateStatus("📷 Requesting camera access...");

//     const stream = await navigator.mediaDevices.getUserMedia({
//       video: {
//         width: { ideal: 640 },
//         height: { ideal: 480 },
//         facingMode: "user",
//       },
//       audio: false,
//     });

//     video = document.getElementById("video");
//     if (!video) {
//       throw new Error("Video element not found");
//     }
    
// 	    video.srcObject = stream;

// 	    video.onloadedmetadata = function () {
// 	      configureCaptureCanvas();
// 	      updateStatus("✅ Camera ready! Look at camera and blink...");
// 	      setTimeout(() => startCapturing(), 500);
// 	    };

//     video.onerror = function(err) {
//       console.error("Video element error:", err);
//       updateStatus("❌ Video error");
//       showToaster("Video playback error", "error");
//       showButtons();
//     };

//   } catch (err) {
//     console.error("Camera error:", err);
//     updateStatus("❌ Camera access denied");
//     showToaster("Camera error: " + err.message, "error");
//     showButtons();
//     stopCamera();
//   }
// }

// function startCapturing() {
//   if (isProcessing) {
//     console.log("Already processing, skipping startCapturing");
//     return;
//   }
  
//   isProcessing = true;
//   showSpinner(true);
//   consecutiveErrors = 0;

//   console.log("Starting frame capture...");

//   captureInterval = setInterval(async () => {
//     if (shouldStopSending || isCancelling) {
//       console.log("Stopping capture (shouldStopSending or isCancelling)");
//       return;
//     }
    
//     if (!video || !video.srcObject || !video.srcObject.active) {
//       console.log("Video not ready");
//       return;
//     }

//     try {
//       const ctx = canvas.getContext("2d");
//       ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
//       // OLD:
//       // const frameData = canvas.toDataURL("image/jpeg", 0.7);
//       const frameData = canvas.toDataURL("image/jpeg", captureProfile.jpegQuality);

// 	      const response = await fetch("/faceapi/api/process_frame", {
// 	        method: "POST",
// 	        headers: { "Content-Type": "application/json" },
// 	        // OLD:
// 	        // body: JSON.stringify({ frame: frameData, client_id: clientId }),
// 	        body: JSON.stringify({
// 	          frame: frameData,
// 	          client_id: clientId,
// 	          device: apiDeviceType,
// 	        }),
// 	      });

//       if (!response.ok) {
//         throw new Error(`HTTP ${response.status}`);
//       }

//       const result = await response.json();
//       consecutiveErrors = 0;

//       if (result.stop_sending === true || result.final === true || result.completed === true) {
//         console.log("Final response received:", result);
//         stopSending();
//         handleFinalResponse(result);
//         return;
//       }

//       if (result.in_progress === false) {
//         console.log("Process stopped by server:", result);
//         stopSending();
//         handleFinalResponse(result);
//         return;
//       }

// 	      // OLD:
// 	      // if (result.status) {
// 	      //   updateStatus(result.status);
// 	      // } else if (result.error) {
// 	      //   if (result.error !== "No face" && result.error !== "Bad frame" && result.error !== "Too dark" && result.error !== "Too bright") {
// 	      //     updateStatus("⚠️ " + result.error);
// 	      //   }
// 	      // } else if (result.liveness !== undefined) {
// 	      //   updateStatus(`🔄 Matching: ${result.liveness}%`);
// 	      // }
// 	      if (result.status) {
// 	        updateStatus(result.status);
// 	      } else if (result.message) {
// 	        updateStatus(result.message);
// 	      } else if (result.error) {
// 	        if (result.error !== "No face" && result.error !== "Bad frame" && result.error !== "Too dark" && result.error !== "Too bright") {
// 	          updateStatus("⚠️ " + result.error);
// 	        }
//       } else if (result.liveness !== undefined) {
//         updateStatus(`🔄 Matching: ${result.liveness}%`);
//       }

//     } catch (err) {
//       consecutiveErrors++;
//       console.error(`Capture error (${consecutiveErrors}/${maxConsecutiveErrors}):`, err);
      
//       if (consecutiveErrors >= maxConsecutiveErrors) {
//         console.error("Too many consecutive errors, stopping");
//         stopSending();
//         updateStatus("❌ Connection error");
//         showToaster("Connection error - Please try again", "error");
//         showButtons();
//       }
//     }
//   // OLD:
//   // }, 300);
//   }, captureProfile.captureIntervalMs);
// }

// function handleFinalResponse(result) {
//   console.log("Handling final response:", result);
  
//   isProcessing = false;
//   showSpinner(false);
//   const finalMsg = result.error || result.message;

//   if (result.success === true && result.face_id) {
//     displayFaceId(result.face_id);
//     showToaster("✅ Login successful!", "success");
//     updateStatus("✅ Login successful!");
//     showButtons();
//   } else if (finalMsg) {
//     const errorMsg = finalMsg;
    
//     if (errorMsg.includes("not found") || errorMsg.includes("Not found")) {
//       showToaster("❌ User not found - Please register", "error");
//       updateStatus("❌ User not found");
//     } else if (errorMsg.includes("Photo") || errorMsg.includes("photo")) {
//       showToaster("📸 Photo detected! Use live camera", "error");
//       updateStatus("📸 Photo detected - Use live camera");
//     } else if (errorMsg.includes("Timeout") || errorMsg.includes("timeout")) {
//       showToaster("⏱️ Timeout - Please try again", "error");
//       updateStatus("⏱️ Timeout - Try again");
//     } else if (errorMsg.includes("Cancelled") || errorMsg.includes("cancelled")) {
//       updateStatus("🛑 Cancelled");
//       showButtons();
//       return;
//     } else if (errorMsg.includes("No users") || result.no_users === true) {
//       const loginContainer = document.getElementById("loginContainer");
//       const noUsersWarning = document.getElementById("noUsersWarning");
      
//       if (loginContainer) loginContainer.style.display = "none";
//       if (noUsersWarning) noUsersWarning.style.display = "block";
      
//       showToaster("No users registered", "error");
//       updateStatus("❌ No users registered");
//       return;
//     } else {
//       showToaster("❌ " + errorMsg, "error");
//       updateStatus("❌ " + errorMsg);
//     }
//     showButtons();
//   } else {
//     updateStatus("❌ Unknown error");
//     showToaster("An error occurred", "error");
//     showButtons();
//   }
// }

// function stopCamera() {
//   if (video && video.srcObject) {
//     video.srcObject.getTracks().forEach((track) => track.stop());
//     video.srcObject = null;
//   }
//   if (video) {
//     video.pause();
//   }
// }

// function retryLogin() {
//   console.log("Retrying login...");
  
//   const faceIdDisplay = document.getElementById("faceIdDisplay");
//   const loginContainer = document.getElementById("loginContainer");
//   const noUsersWarning = document.getElementById("noUsersWarning");
  
//   if (faceIdDisplay) faceIdDisplay.classList.remove("show");
//   if (loginContainer) loginContainer.style.display = "block";
//   if (noUsersWarning) noUsersWarning.style.display = "none";
  
//   hideButtons();
//   stopCamera();
  
//   isProcessing = false;
//   isCancelling = false;
//   shouldStopSending = false;
//   consecutiveErrors = 0;
  
//   if (captureInterval) {
//     clearInterval(captureInterval);
//     captureInterval = null;
//   }
  
//   setTimeout(() => {
//     initCamera();
//   }, 500);
// }

// window.onload = function () {
//   console.log("Page loaded, initializing camera...");

//   // 💓 HEARTBEAT: Ping server every 4 minutes (240,000 ms) to prevent Render sleep
//   setInterval(async () => {
//     try {
//         console.log("💓 Sending keep-alive ping...");
//         await fetch("/api/keep_alive");
//     } catch (err) {
//         console.error("Keep-alive failed:", err);
//     }
//   }, 240000);

//   setTimeout(() => {
//     initCamera();
//   }, 300);
// };

// window.onbeforeunload = function () {
//   stopCamera();
//   if (captureInterval) {
//     clearInterval(captureInterval);
//   }
// };




let video = null,
  canvas = null,
  clientId = null;
let captureInterval = null;
let isProcessing = false;
let isCancelling = false;
let shouldStopSending = false;
// OLD:
// Login did not track an in-flight frame request, so mobile could stack
// overlapping process_frame calls while the server was still analyzing.
let isFetching = false;
let consecutiveErrors = 0;
// let maxConsecutiveErrors = 5;
let maxConsecutiveErrors = 8;

function getPortableDeviceType() {
  const ua = navigator.userAgent || "";
  const isTouchMac = navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1;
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
    return { maxSide: 640, jpegQuality: 0.82, captureIntervalMs: 160 };
    // return { maxSide: 640, jpegQuality: 0.82, captureIntervalMs: 220 };
  }
  return { maxSide: 720, jpegQuality: 0.78, captureIntervalMs: 180 };
}

const captureProfile = getCaptureProfile();

function generateClientId() {
  return "client_" + Math.random().toString(36).substr(2, 9) + Date.now();
}

function showToaster(message, type = "success") {
  const toaster = document.getElementById("toaster");
  toaster.textContent = message;
  toaster.className = "toaster " + type;
  toaster.style.display = "block";
  setTimeout(() => {
    toaster.style.display = "none";
  }, 5000);
}

function updateStatus(text) {
  const statusEl = document.getElementById("statusText");
  if (statusEl) {
    statusEl.textContent = text;
  }
}

function showSpinner(show) {
  const spinner = document.getElementById("spinner");
  if (spinner) {
    spinner.style.display = show ? "block" : "none";
  }
}

function displayFaceId(faceId) {
  const faceIdValue = document.getElementById("faceIdValue");
  const faceIdDisplay = document.getElementById("faceIdDisplay");
  if (faceIdValue) faceIdValue.textContent = faceId;
  if (faceIdDisplay) faceIdDisplay.classList.add("show");
}

function showButtons() {
  const buttonGroup = document.getElementById("buttonGroup");
  if (buttonGroup) {
    buttonGroup.style.display = "grid";
  }
}

function hideButtons() {
  const buttonGroup = document.getElementById("buttonGroup");
  if (buttonGroup) {
    buttonGroup.style.display = "none";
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

function stopSending() {
  shouldStopSending = true;
  if (captureInterval) {
    clearInterval(captureInterval);
    captureInterval = null;
  }
  stopCamera();
  showSpinner(false);
}

async function cancelLogin() {
  if (isCancelling) return;
  isCancelling = true;

  try {
    stopSending();
    if (clientId) {
      await fetch("/faceapi/api/cancel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ client_id: clientId }),
      }).catch(err => console.error("Cancel request failed:", err));
    }
    updateStatus("🛑 Login cancelled");
    showToaster("Login cancelled", "info");
    showButtons();
  } catch (err) {
    console.error("Cancel error:", err);
  } finally {
    isProcessing = false;
    isCancelling = false;
    consecutiveErrors = 0;
  }
}

async function initCamera() {
  try {
    hideButtons();
    shouldStopSending = false;
    consecutiveErrors = 0;
	    
	    canvas = document.createElement("canvas");
	    // OLD:
	    // canvas.width = 640;
	    // canvas.height = 480;
	    canvas.width = 640;
	    canvas.height = 480;

    clientId = generateClientId();
    console.log("Initializing login with client_id:", clientId);

    updateStatus("🔄 Initializing...");

    const initRes = await fetch("/faceapi/api/init_login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ client_id: clientId }),
    });

    if (!initRes.ok) {
      throw new Error(`Server error: ${initRes.status}`);
    }

    const initData = await initRes.json();
    console.log("Init response:", initData);

    if (initData.error || initData.no_users) {
      const loginContainer = document.getElementById("loginContainer");
      const noUsersWarning = document.getElementById("noUsersWarning");
      
      if (loginContainer) loginContainer.style.display = "none";
      if (noUsersWarning) noUsersWarning.style.display = "block";
      
      showToaster("No users registered. Please register first.", "error");
      updateStatus("❌ No users registered");
      return;
    }

    updateStatus("📷 Requesting camera access...");

    const stream = await navigator.mediaDevices.getUserMedia({
      video: {
        width: { ideal: 640 },
        height: { ideal: 480 },
        facingMode: "user",
      },
      audio: false,
    });

    const track = stream.getVideoTracks()[0];

    try {
      const capabilities = track.getCapabilities();
      const advanced = [];

      // if (capabilities.facingMode){
      if (capabilities.focusMode){
        advanced.push({ focusMode: "continuous"});
      }
      if (capabilities.exposureMode){
        advanced.push({ exposureMode: "continuous"});
      }

      if (advanced.length > 0) {
        await track.applyConstraints({ advanced });
        console.log("Applied advanced constraints:", advanced);
      }

    } catch (error) {
      console.error("Camera stabilization not supported:", error);
    }

    video = document.getElementById("video");
    if (!video) {
      throw new Error("Video element not found");
    }
    
	    video.srcObject = stream;

	    video.onloadedmetadata = function () {
	      configureCaptureCanvas();
	      updateStatus("✅ Camera ready! Look at camera and blink...");
	      setTimeout(() => startCapturing(), 500);
	    };

    video.onerror = function(err) {
      console.error("Video element error:", err);
      updateStatus("❌ Video error");
      showToaster("Video playback error", "error");
      showButtons();
    };

  } catch (err) {
    console.error("Camera error:", err);
    updateStatus("❌ Camera access denied");
    showToaster("Camera error: " + err.message, "error");
    showButtons();
    stopCamera();
  }
}

function startCapturing() {
  if (isProcessing) {
    console.log("Already processing, skipping startCapturing");
    return;
  }
  
  isProcessing = true;
  showSpinner(true);
  consecutiveErrors = 0;

  console.log("Starting frame capture...");

  captureInterval = setInterval(async () => {
    if (shouldStopSending || isCancelling) {
      console.log("Stopping capture (shouldStopSending or isCancelling)");
      return;
    }

    // OLD:
    // No single-flight guard here; setInterval could send another mobile frame
    // before the previous request finished.
    if (isFetching) return;
    
    if (!video || !video.srcObject || !video.srcObject.active) {
      console.log("Video not ready");
      return;
    }

    try {
      isFetching = true;
      const ctx = canvas.getContext("2d");
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      // OLD:
      // const frameData = canvas.toDataURL("image/jpeg", 0.7);
      const frameData = canvas.toDataURL("image/jpeg", captureProfile.jpegQuality);

	      const response = await fetch("/faceapi/api/process_frame", {
	        method: "POST",
	        headers: { "Content-Type": "application/json" },
	        // OLD:
	        // body: JSON.stringify({ frame: frameData, client_id: clientId }),
	        body: JSON.stringify({
	          frame: frameData,
	          client_id: clientId,
	          device: apiDeviceType,
	        }),
	      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const result = await response.json();
      consecutiveErrors = 0;

      if (result.stop_sending === true || result.final === true || result.completed === true) {
        console.log("Final response received:", result);
        stopSending();
        handleFinalResponse(result);
        return;
      }

      if (result.in_progress === false) {
        console.log("Process stopped by server:", result);
        stopSending();
        handleFinalResponse(result);
        return;
      }

	      // OLD:
	      // if (result.status) {
	      //   updateStatus(result.status);
	      // } else if (result.error) {
	      //   if (result.error !== "No face" && result.error !== "Bad frame" && result.error !== "Too dark" && result.error !== "Too bright") {
	      //     updateStatus("⚠️ " + result.error);
	      //   }
	      // } else if (result.liveness !== undefined) {
	      //   updateStatus(`🔄 Matching: ${result.liveness}%`);
	      // }
	      if (result.status) {
	        updateStatus(result.status);
	      } else if (result.message) {
	        updateStatus(result.message);
	      } else if (result.error) {
	        if (result.error !== "No face" && result.error !== "Bad frame" && result.error !== "Too dark" && result.error !== "Too bright") {
	          updateStatus("⚠️ " + result.error);
	        }
      } else if (result.liveness !== undefined) {
        updateStatus(`🔄 Matching: ${result.liveness}%`);
      }

    } catch (err) {
      consecutiveErrors++;
      console.error(`Capture error (${consecutiveErrors}/${maxConsecutiveErrors}):`, err);
      
      if (consecutiveErrors >= maxConsecutiveErrors) {
        console.error("Too many consecutive errors, stopping");
        stopSending();
        updateStatus("❌ Connection error");
        showToaster("Connection error - Please try again", "error");
        showButtons();
      }
    } finally {
      isFetching = false;
    }
  // OLD:
  // }, 300);
  }, captureProfile.captureIntervalMs);
}

function handleFinalResponse(result) {
  console.log("Handling final response:", result);
  
  isProcessing = false;
  showSpinner(false);
  const finalMsg = result.error || result.message;

  if (result.success === true && result.face_id) {
    displayFaceId(result.face_id);
    showToaster("✅ Login successful!", "success");
    updateStatus("✅ Login successful!");
    showButtons();
  } else if (finalMsg) {
    const errorMsg = finalMsg;
    
    if (errorMsg.includes("not found") || errorMsg.includes("Not found")) {
      showToaster("❌ User not found - Please register", "error");
      updateStatus("❌ User not found");
    } else if (errorMsg.includes("Photo") || errorMsg.includes("photo")) {
      showToaster("📸 Photo detected! Use live camera", "error");
      updateStatus("📸 Photo detected - Use live camera");
    } else if (errorMsg.includes("Timeout") || errorMsg.includes("timeout")) {
      showToaster("⏱️ Timeout - Please try again", "error");
      updateStatus("⏱️ Timeout - Try again");
    } else if (errorMsg.includes("Cancelled") || errorMsg.includes("cancelled")) {
      updateStatus("🛑 Cancelled");
      showButtons();
      return;
    } else if (errorMsg.includes("No users") || result.no_users === true) {
      const loginContainer = document.getElementById("loginContainer");
      const noUsersWarning = document.getElementById("noUsersWarning");
      
      if (loginContainer) loginContainer.style.display = "none";
      if (noUsersWarning) noUsersWarning.style.display = "block";
      
      showToaster("No users registered", "error");
      updateStatus("❌ No users registered");
      return;
    } else {
      showToaster("❌ " + errorMsg, "error");
      updateStatus("❌ " + errorMsg);
    }
    showButtons();
  } else {
    updateStatus("❌ Unknown error");
    showToaster("An error occurred", "error");
    showButtons();
  }
}

function stopCamera() {
  if (video && video.srcObject) {
    video.srcObject.getTracks().forEach((track) => track.stop());
    video.srcObject = null;
  }
  if (video) {
    video.pause();
  }
}

function retryLogin() {
  console.log("Retrying login...");
  
  const faceIdDisplay = document.getElementById("faceIdDisplay");
  const loginContainer = document.getElementById("loginContainer");
  const noUsersWarning = document.getElementById("noUsersWarning");
  
  if (faceIdDisplay) faceIdDisplay.classList.remove("show");
  if (loginContainer) loginContainer.style.display = "block";
  if (noUsersWarning) noUsersWarning.style.display = "none";
  
  hideButtons();
  stopCamera();
  
  isProcessing = false;
  isCancelling = false;
  shouldStopSending = false;
  consecutiveErrors = 0;
  
  if (captureInterval) {
    clearInterval(captureInterval);
    captureInterval = null;
  }
  
  setTimeout(() => {
    initCamera();
  }, 500);
}

window.onload = function () {
  console.log("Page loaded, initializing camera...");

  // 💓 HEARTBEAT: Ping server every 4 minutes (240,000 ms) to prevent Render sleep
  setInterval(async () => {
    try {
        console.log("💓 Sending keep-alive ping...");
        await fetch("/api/keep_alive");
    } catch (err) {
        console.error("Keep-alive failed:", err);
    }
  }, 240000);

  setTimeout(() => {
    initCamera();
  }, 300);
};

window.onbeforeunload = function () {
  stopCamera();
  if (captureInterval) {
    clearInterval(captureInterval);
  }
};
