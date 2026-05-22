// async function initCamera() {
//   const video = document.getElementById("video");

//   const stream = await navigator.mediaDevices.getUserMedia({
//     video: { 
//       facingMode: "user",
//       width: { ideal: 720 }, 
//       height: { ideal: 720 },
//       // width: { ideal: 640 }, 
//       // height: { ideal: 480 },
//       frameRate: { ideal: 24},
//       // exposureMode: "continuous",
//       // focusMode: "continuous",
//       // whiteBalanceMode: "continuous" 
//     },
//     audio: false
//   });

//   video.srcObject = stream;

//   // REQUIRED inside iframe
//   await video.play();
// }

// initCamera();


// async function initCamera() {
//   const video = document.getElementById("video");

//   const stream = await navigator.mediaDevices.getUserMedia({
//     video: { 
//       facingMode: "user",
//       // width: { ideal: 720 }, 
//       // height: { ideal: 720 },
//       width: { ideal: 640 }, 
//       height: { ideal: 480 },
//       frameRate: { ideal: 24},
//       // exposureMode: "continuous",
//       // focusMode: "continuous",
//       // whiteBalanceMode: "continuous" 
//     },
//     audio: false
//   });

//   video.srcObject = stream;

//   // REQUIRED inside iframe
//   await video.play();
// }

// initCamera();








async function initCamera() {
  const video = document.getElementById("video");

  const stream = await navigator.mediaDevices.getUserMedia({
    video: { 
      facingMode: "user",
      // width: { ideal: 720 }, 
      // height: { ideal: 720 },
      width: { ideal: 640 }, 
      height: { ideal: 480 },
      frameRate: { ideal: 24},
      // exposureMode: "continuous",
      // focusMode: "continuous",
      // whiteBalanceMode: "continuous" 
    },
    audio: false
  });

  video.srcObject = stream;

  // REQUIRED inside iframe
  await video.play();
}

initCamera();

