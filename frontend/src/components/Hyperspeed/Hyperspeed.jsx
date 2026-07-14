import { useEffect, useRef } from 'react';
import './Hyperspeed.css';

const DEFAULT_EFFECT_OPTIONS = {
  onSpeedUp: () => {},
  onSlowDown: () => {},
  distortion: 'turbulentDistortion',
  length: 400,
  roadWidth: 10,
  islandWidth: 2,
  lanesPerRoad: 4,
  fov: 90,
  fovSpeedUp: 150,
  speedUp: 2,
  carLightsFade: 0.4,
  totalSideLightSticks: 20,
  lightPairsPerRoadWay: 40,
  shoulderLinesWidthPercentage: 0.05,
  brokenLinesWidthPercentage: 0.1,
  brokenLinesLengthPercentage: 0.5,
  lightStickWidth: [0.12, 0.5],
  lightStickHeight: [1.3, 1.7],
  movingAwaySpeed: [60, 80],
  movingCloserSpeed: [-120, -160],
  carLightsLength: [400 * 0.03, 400 * 0.2],
  carLightsRadius: [0.05, 0.14],
  carWidthPercentage: [0.3, 0.5],
  carShiftX: [-0.8, 0.8],
  carFloorSeparation: [0, 5],
  colors: {
    roadColor: 0x080808,
    islandColor: 0x0a0a0a,
    background: 0x000000,
    shoulderLines: 0xffffff,
    brokenLines: 0xffffff,
    leftCars: [0xd856bf, 0x6750a2, 0xc247ac],
    rightCars: [0x03b3c3, 0x0e5ea5, 0x324555],
    sticks: 0x03b3c3
  }
};

const Hyperspeed = ({ effectOptions = {} }) => {
  const hyperspeed = useRef(null);
  const appRef = useRef(null);

  useEffect(() => {
    if (appRef.current) {
      appRef.current.dispose();
      appRef.current = null;
    }
    const container = hyperspeed.current;
    if (!container) return;

    // Dynamically import Three.js
    Promise.all([
      import('three'),
      import('postprocessing')
    ]).then(([THREE, postprocessing]) => {
      const { BloomEffect, EffectComposer, EffectPass, RenderPass, SMAAEffect, SMAAPreset } = postprocessing;

      const mountainUniforms = { uFreq: { value: new THREE.Vector3(3, 6, 10) }, uAmp: { value: new THREE.Vector3(30, 30, 20) } };
      const xyUniforms = { uFreq: { value: new THREE.Vector2(5, 2) }, uAmp: { value: new THREE.Vector2(25, 15) } };
      const LongRaceUniforms = { uFreq: { value: new THREE.Vector2(2, 3) }, uAmp: { value: new THREE.Vector2(35, 10) } };
      const turbulentUniforms = { uFreq: { value: new THREE.Vector4(4, 8, 8, 1) }, uAmp: { value: new THREE.Vector4(25, 5, 10, 10) } };
      const deepUniforms = { uFreq: { value: new THREE.Vector2(4, 8) }, uAmp: { value: new THREE.Vector2(10, 20) }, uPowY: { value: new THREE.Vector2(20, 2) } };

      let nsin = val => Math.sin(val) * 0.5 + 0.5;

      const distortions = {
        turbulentDistortion: {
          uniforms: turbulentUniforms,
          getDistortion: `
            uniform vec4 uFreq; uniform vec4 uAmp;
            float nsin(float val){ return sin(val) * 0.5 + 0.5; }
            #define PI 3.14159265358979
            float getDistortionX(float progress){ return (cos(PI * progress * uFreq.r + uTime) * uAmp.r + pow(cos(PI * progress * uFreq.g + uTime * (uFreq.g / uFreq.r)), 2.) * uAmp.g); }
            float getDistortionY(float progress){ return (-nsin(PI * progress * uFreq.b + uTime) * uAmp.b + -pow(nsin(PI * progress * uFreq.a + uTime / (uFreq.b / uFreq.a)), 5.) * uAmp.a); }
            vec3 getDistortion(float progress){ return vec3(getDistortionX(progress) - getDistortionX(0.0125), getDistortionY(progress) - getDistortionY(0.0125), 0.); }
          `,
          getJS: (progress, time) => {
            const uFreq = turbulentUniforms.uFreq.value;
            const uAmp = turbulentUniforms.uAmp.value;
            const getX = p => Math.cos(Math.PI * p * uFreq.x + time) * uAmp.x + Math.pow(Math.cos(Math.PI * p * uFreq.y + time * (uFreq.y / uFreq.x)), 2) * uAmp.y;
            const getY = p => -nsin(Math.PI * p * uFreq.z + time) * uAmp.z - Math.pow(nsin(Math.PI * p * uFreq.w + time / (uFreq.z / uFreq.w)), 5) * uAmp.w;
            let distortion = new THREE.Vector3(getX(progress) - getX(progress + 0.007), getY(progress) - getY(progress + 0.007), 0);
            let lookAtAmp = new THREE.Vector3(-2, -5, 0);
            let lookAtOffset = new THREE.Vector3(0, 0, -10);
            return distortion.multiply(lookAtAmp).add(lookAtOffset);
          }
        }
      };

      const options = {
        ...DEFAULT_EFFECT_OPTIONS,
        ...effectOptions,
        colors: { ...DEFAULT_EFFECT_OPTIONS.colors, ...effectOptions.colors }
      };
      options.distortion = distortions[options.distortion] || distortions.turbulentDistortion;

      const random = base => Array.isArray(base) ? Math.random() * (base[1] - base[0]) + base[0] : Math.random() * base;
      const pickRandom = arr => Array.isArray(arr) ? arr[Math.floor(Math.random() * arr.length)] : arr;
      function lerp(current, target, speed = 0.1, limit = 0.001) {
        let change = (target - current) * speed;
        if (Math.abs(change) < limit) change = target - current;
        return change;
      }

      class App {
        constructor(container, options) {
          this.options = options;
          this.container = container;
          this.hasValidSize = false;
          const initW = Math.max(1, container.offsetWidth);
          const initH = Math.max(1, container.offsetHeight);
          this.renderer = new THREE.WebGLRenderer({ antialias: false, alpha: true });
          this.renderer.setSize(initW, initH, false);
          this.renderer.setPixelRatio(window.devicePixelRatio);
          this.composer = new EffectComposer(this.renderer);
          container.append(this.renderer.domElement);
          this.camera = new THREE.PerspectiveCamera(options.fov, initW / initH, 0.1, 10000);
          this.camera.position.set(0, 8, -5);
          this.scene = new THREE.Scene();
          let fog = new THREE.Fog(options.colors.background, options.length * 0.2, options.length * 500);
          this.scene.fog = fog;
          this.fogUniforms = { fogColor: { value: fog.color }, fogNear: { value: fog.near }, fogFar: { value: fog.far } };
          this.clock = new THREE.Clock();
          this.fovTarget = options.fov;
          this.speedUpTarget = 0;
          this.speedUp = 0;
          this.timeOffset = 0;
          this.tick = this.tick.bind(this);
          this.onWindowResize = this.onWindowResize.bind(this);
          this.onMouseDown = this.onMouseDown.bind(this);
          this.onMouseUp = this.onMouseUp.bind(this);
          window.addEventListener('resize', this.onWindowResize);
          container.addEventListener('mousedown', this.onMouseDown);
          container.addEventListener('mouseup', this.onMouseUp);
        }

        onWindowResize() {
          const w = this.container.offsetWidth;
          const h = this.container.offsetHeight;
          if (w <= 0 || h <= 0) return;
          this.renderer.setSize(w, h);
          this.camera.aspect = w / h;
          this.camera.updateProjectionMatrix();
          this.composer.setSize(w, h);
        }
        onMouseDown() { this.fovTarget = this.options.fovSpeedUp; this.speedUpTarget = this.options.speedUp; }
        onMouseUp() { this.fovTarget = this.options.fov; this.speedUpTarget = 0; }

        init() {
          this.renderPass = new RenderPass(this.scene, this.camera);
          this.bloomPass = new EffectPass(this.camera, new BloomEffect({ luminanceThreshold: 0.2, luminanceSmoothing: 0, resolutionScale: 1 }));
          const smaaPass = new EffectPass(this.camera, new SMAAEffect({ preset: SMAAPreset.MEDIUM, searchImage: SMAAEffect.searchImageDataURL, areaImage: SMAAEffect.areaImageDataURL }));
          this.renderPass.renderToScreen = false;
          this.bloomPass.renderToScreen = false;
          smaaPass.renderToScreen = true;
          this.composer.addPass(this.renderPass);
          this.composer.addPass(this.bloomPass);
          this.composer.addPass(smaaPass);

          const THREE = window.THREE || {};
          // Create road planes
          const createPlane = (side, width, isRoad) => {
            const geo = new (THREE.PlaneGeometry || require('three').PlaneGeometry)(width, this.options.length, 20, 100);
            const color = isRoad ? this.options.colors.roadColor : this.options.colors.islandColor;
            const mat = new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide });
            const mesh = new THREE.Mesh(geo, mat);
            mesh.rotation.x = -Math.PI / 2;
            mesh.position.z = -this.options.length / 2;
            mesh.position.x += (this.options.islandWidth / 2 + this.options.roadWidth / 2) * side;
            this.scene.add(mesh);
            return mesh;
          };
          this.leftRoad = createPlane(-1, this.options.roadWidth, true);
          this.rightRoad = createPlane(1, this.options.roadWidth, true);
          this.island = createPlane(0, this.options.islandWidth, false);

          this.tick();
        }

        update(delta) {
          let lerpPercentage = Math.exp(-(-60 * Math.log2(1 - 0.1)) * delta);
          this.speedUp += lerp(this.speedUp, this.speedUpTarget, lerpPercentage, 0.00001);
          this.timeOffset += this.speedUp * delta;
          let time = this.clock.elapsedTime + this.timeOffset;
          let fovChange = lerp(this.camera.fov, this.fovTarget, lerpPercentage);
          if (fovChange !== 0) this.camera.fov += fovChange * delta * 6;
          if (this.options.distortion?.getJS) {
            const dist = this.options.distortion.getJS(0.025, time);
            this.camera.lookAt(new THREE.Vector3(this.camera.position.x + dist.x, this.camera.position.y + dist.y, this.camera.position.z + dist.z));
          }
          this.camera.updateProjectionMatrix();
        }

        render(delta) { this.composer.render(delta); }

        tick() {
          if (!this.hasValidSize) {
            const w = this.container.offsetWidth;
            const h = this.container.offsetHeight;
            if (w > 0 && h > 0) {
              this.renderer.setSize(w, h);
              this.camera.aspect = w / h;
              this.camera.updateProjectionMatrix();
              this.composer.setSize(w, h);
              this.hasValidSize = true;
            } else { requestAnimationFrame(this.tick); return; }
          }
          const delta = this.clock.getDelta();
          this.render(delta);
          this.update(delta);
          requestAnimationFrame(this.tick);
        }

        dispose() {
          window.removeEventListener('resize', this.onWindowResize);
          this.container.removeEventListener('mousedown', this.onMouseDown);
          this.container.removeEventListener('mouseup', this.onMouseUp);
          this.renderer.dispose();
          this.composer.dispose();
        }
      }

      const app = new App(container, options);
      app.init();
      appRef.current = app;
    }).catch(e => console.error('Hyperspeed init failed:', e));

    return () => { if (appRef.current) { appRef.current.dispose(); appRef.current = null; } };
  }, [effectOptions]);

  return <div id="lights" ref={hyperspeed}></div>;
};

export default Hyperspeed;
