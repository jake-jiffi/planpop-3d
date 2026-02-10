'use client';

import { useRef, useEffect, useMemo, useCallback, useState } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import { OrbitControls, PointerLockControls } from '@react-three/drei';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import type { PointerLockControls as PointerLockControlsImpl } from 'three-stdlib';
import * as THREE from 'three';

export type ControlMode = 'orbit' | 'walk';

export interface ControlsProps {
  mode: ControlMode;
  realismMode?: boolean;
  /** Callback when pointer lock state changes */
  onPointerLockChange?: (isLocked: boolean) => void;
}

// Movement constants
const MOVE_SPEED = 5;
const SPRINT_MULTIPLIER = 2.5;
const ORBIT_MOVE_SPEED = 15;
const ORBIT_SPRINT_MULTIPLIER = 2;
const PLAYER_HEIGHT = 1.65; // Average adult eye height
const COLLISION_DISTANCE = 0.5;
const JUMP_FORCE = 8;
const GRAVITY = 20;

// Realism mode constants
const WALK_FOV = 65; // More natural peripheral vision for first-person
const ORBIT_FOV = 50; // Original FOV for orbit mode

// Head bob - based on research: natural walking frequency is ~1.8 Hz (steps per second)
// Amplitude should be subtle - human visual system compensates for natural head movement
const HEAD_BOB_AMPLITUDE = 0.025; // Subtle vertical movement (m)
const HEAD_BOB_HORIZONTAL = 0.012; // Even more subtle side-to-side sway (m)
const HEAD_BOB_FREQUENCY = 1.8; // Natural walking frequency in Hz (~108 steps/min)
const HEAD_BOB_SPRINT_MULT = 1.4; // Faster bob when sprinting

// Momentum physics - friction-based deceleration feels more natural than lerp
const MAX_VELOCITY = 5; // Maximum movement velocity (m/s)
const ACCELERATION = 25; // How fast to reach max speed
const FRICTION = 8; // Deceleration when no input (velocity * friction * delta)
const SPRINT_FRICTION = 6; // Less friction when sprinting for longer slides

function HumanReference(): JSX.Element {
  return (
    <group position={[2, 0.9, 0]}>
      {/* Body capsule approximated with a cylinder */}
      <mesh position={[0, 0, 0]}>
        <cylinderGeometry args={[0.2, 0.2, 1.4, 16]} />
        <meshStandardMaterial
          color="#3b82f6"
          transparent
          opacity={0.35}
        />
      </mesh>
      {/* Head sphere */}
      <mesh position={[0, 0.9, 0]}>
        <sphereGeometry args={[0.2, 16, 16]} />
        <meshStandardMaterial
          color="#3b82f6"
          transparent
          opacity={0.35}
        />
      </mesh>
    </group>
  );
}

/**
 * Orbit controls with WASD movement support.
 * Moves the camera and orbit target together for panning.
 * Shift = faster movement.
 */
function OrbitControlsWithKeys(): JSX.Element {
  const { camera } = useThree();
  const controlsRef = useRef<OrbitControlsImpl>(null);
  const keysRef = useRef<Record<string, boolean>>({});
  const moveDirection = useMemo(() => new THREE.Vector3(), []);
  const cameraDirection = useMemo(() => new THREE.Vector3(), []);
  const sideDirection = useMemo(() => new THREE.Vector3(), []);

  // Set FOV for orbit mode
  useEffect(() => {
    if (camera instanceof THREE.PerspectiveCamera) {
      camera.fov = ORBIT_FOV;
      camera.updateProjectionMatrix();
    }
  }, [camera]);

  const handleKeyDown = useCallback((e: KeyboardEvent) => {
    if (['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'ShiftLeft', 'ShiftRight'].includes(e.code)) {
      keysRef.current[e.code] = true;
    }
  }, []);

  const handleKeyUp = useCallback((e: KeyboardEvent) => {
    keysRef.current[e.code] = false;
  }, []);

  useEffect(() => {
    document.addEventListener('keydown', handleKeyDown);
    document.addEventListener('keyup', handleKeyUp);

    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.removeEventListener('keyup', handleKeyUp);
    };
  }, [handleKeyDown, handleKeyUp]);

  useFrame((_, delta) => {
    const keys = keysRef.current;
    const controls = controlsRef.current;

    if (!controls) return;

    const forward = Number(keys['KeyW'] || keys['ArrowUp'] || false) - Number(keys['KeyS'] || keys['ArrowDown'] || false);
    const strafe = Number(keys['KeyD'] || keys['ArrowRight'] || false) - Number(keys['KeyA'] || keys['ArrowLeft'] || false);

    if (forward === 0 && strafe === 0) return;

    const isSprinting = keys['ShiftLeft'] || keys['ShiftRight'];
    const speedMultiplier = isSprinting ? ORBIT_SPRINT_MULTIPLIER : 1;

    camera.getWorldDirection(cameraDirection);
    cameraDirection.y = 0;
    cameraDirection.normalize();

    sideDirection.crossVectors(camera.up, cameraDirection).normalize().negate();

    moveDirection
      .set(0, 0, 0)
      .addScaledVector(cameraDirection, forward)
      .addScaledVector(sideDirection, strafe)
      .normalize();

    const moveDistance = ORBIT_MOVE_SPEED * speedMultiplier * delta;

    camera.position.addScaledVector(moveDirection, moveDistance);
    controls.target.addScaledVector(moveDirection, moveDistance);
    controls.update();
  });

  return (
    <OrbitControls
      ref={controlsRef}
      enableDamping
      dampingFactor={0.1}
      enablePan
      enableZoom
      minDistance={1}
      maxDistance={200}
      minPolarAngle={0}
      maxPolarAngle={Math.PI * 0.99}
      makeDefault
    />
  );
}

interface WalkControlsProps {
  realismMode: boolean;
  onPointerLockChange?: (isLocked: boolean) => void;
}

function WalkControls({ realismMode, onPointerLockChange }: WalkControlsProps): JSX.Element {
  const { camera, scene } = useThree();
  const controlsRef = useRef<PointerLockControlsImpl>(null);
  const keysRef = useRef<Record<string, boolean>>({});
  const velocityY = useRef(0);
  const isGrounded = useRef(true);
  const isLocked = useRef(false);
  const raycaster = useMemo(() => new THREE.Raycaster(), []);
  const frontVector = useMemo(() => new THREE.Vector3(), []);
  const sideVector = useMemo(() => new THREE.Vector3(), []);

  // Velocity-based movement (instead of speed-based)
  const velocity = useRef(new THREE.Vector3(0, 0, 0));
  const inputDirection = useRef(new THREE.Vector3(0, 0, 0));

  // Head bob state
  const headBobTime = useRef(0);
  const baseHeight = useRef(PLAYER_HEIGHT);

  // Set FOV for walk mode
  useEffect(() => {
    if (camera instanceof THREE.PerspectiveCamera) {
      camera.fov = WALK_FOV;
      camera.updateProjectionMatrix();
    }
  }, [camera]);

  const handleKeyDown = useCallback((e: KeyboardEvent) => {
    keysRef.current[e.code] = true;

    // Jump when grounded and locked
    if (e.code === 'Space' && isGrounded.current && isLocked.current) {
      velocityY.current = JUMP_FORCE;
      isGrounded.current = false;
    }
  }, []);

  const handleKeyUp = useCallback((e: KeyboardEvent) => {
    keysRef.current[e.code] = false;
  }, []);

  useEffect(() => {
    camera.position.y = PLAYER_HEIGHT;
    baseHeight.current = PLAYER_HEIGHT;

    document.addEventListener('keydown', handleKeyDown);
    document.addEventListener('keyup', handleKeyUp);

    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.removeEventListener('keyup', handleKeyUp);
    };
  }, [camera, handleKeyDown, handleKeyUp]);

  // Handle pointer lock events
  const handleLock = useCallback(() => {
    isLocked.current = true;
    onPointerLockChange?.(true);
  }, [onPointerLockChange]);

  const handleUnlock = useCallback(() => {
    isLocked.current = false;
    onPointerLockChange?.(false);
  }, [onPointerLockChange]);

  useFrame((_, delta) => {
    // Clamp delta to prevent huge jumps on lag
    const dt = Math.min(delta, 0.1);

    // --- Movement input ---
    const keys = keysRef.current;
    const forward = Number(keys['KeyW'] || keys['ArrowUp'] || false) - Number(keys['KeyS'] || keys['ArrowDown'] || false);
    const strafe = Number(keys['KeyD'] || keys['ArrowRight'] || false) - Number(keys['KeyA'] || keys['ArrowLeft'] || false);

    const isSprinting = keys['ShiftLeft'] || keys['ShiftRight'];
    const maxSpeed = MAX_VELOCITY * (isSprinting ? SPRINT_MULTIPLIER : 1);

    // Calculate movement direction in world space
    camera.getWorldDirection(frontVector);
    frontVector.y = 0;
    frontVector.normalize();

    sideVector.crossVectors(camera.up, frontVector).normalize().negate();

    inputDirection.current
      .set(0, 0, 0)
      .addScaledVector(frontVector, forward)
      .addScaledVector(sideVector, strafe);

    const hasInput = inputDirection.current.lengthSq() > 0;

    if (hasInput) {
      inputDirection.current.normalize();
    }

    // --- Velocity-based physics ---
    if (realismMode) {
      if (hasInput) {
        // Accelerate in input direction
        velocity.current.x += inputDirection.current.x * ACCELERATION * dt;
        velocity.current.z += inputDirection.current.z * ACCELERATION * dt;

        // Clamp to max speed
        const horizontalSpeed = Math.sqrt(velocity.current.x ** 2 + velocity.current.z ** 2);
        if (horizontalSpeed > maxSpeed) {
          const scale = maxSpeed / horizontalSpeed;
          velocity.current.x *= scale;
          velocity.current.z *= scale;
        }
      } else {
        // Apply friction to slow down
        const friction = isSprinting ? SPRINT_FRICTION : FRICTION;
        const frictionMult = 1 - friction * dt;
        velocity.current.x *= Math.max(0, frictionMult);
        velocity.current.z *= Math.max(0, frictionMult);

        // Stop completely if very slow
        if (Math.abs(velocity.current.x) < 0.01) velocity.current.x = 0;
        if (Math.abs(velocity.current.z) < 0.01) velocity.current.z = 0;
      }
    } else {
      // Non-realism: instant velocity
      if (hasInput) {
        velocity.current.x = inputDirection.current.x * maxSpeed;
        velocity.current.z = inputDirection.current.z * maxSpeed;
      } else {
        velocity.current.x = 0;
        velocity.current.z = 0;
      }
    }

    // --- Gravity ---
    velocityY.current -= GRAVITY * dt;
    camera.position.y += velocityY.current * dt;

    // Ground check
    if (camera.position.y <= baseHeight.current) {
      camera.position.y = baseHeight.current;
      velocityY.current = 0;
      isGrounded.current = true;
    }

    // --- Head bob (only in realism mode, while moving and grounded) ---
    const horizontalSpeed = Math.sqrt(velocity.current.x ** 2 + velocity.current.z ** 2);
    const isMoving = horizontalSpeed > 0.1;

    if (realismMode && isMoving && isGrounded.current) {
      // Scale bob frequency with speed - faster movement = faster bob
      const speedRatio = horizontalSpeed / MAX_VELOCITY;
      const bobFreq = HEAD_BOB_FREQUENCY * (1 + speedRatio * (HEAD_BOB_SPRINT_MULT - 1));

      headBobTime.current += bobFreq * dt;

      // Vertical bob (sine wave)
      const verticalBob = Math.sin(headBobTime.current * Math.PI * 2) * HEAD_BOB_AMPLITUDE * speedRatio;

      // Horizontal sway (cosine wave at half frequency for natural gait)
      const horizontalBob = Math.cos(headBobTime.current * Math.PI) * HEAD_BOB_HORIZONTAL * speedRatio;

      baseHeight.current = PLAYER_HEIGHT + verticalBob;
      camera.position.y = baseHeight.current + (velocityY.current > 0 ? velocityY.current * dt : 0);

      // Apply subtle horizontal sway to camera position
      const sway = new THREE.Vector3();
      sway.crossVectors(camera.up, frontVector).normalize();
      camera.position.addScaledVector(sway, horizontalBob * dt * 10); // Smooth application
    } else {
      // Smoothly return to normal height when stopped
      baseHeight.current = THREE.MathUtils.lerp(baseHeight.current, PLAYER_HEIGHT, 5 * dt);
      headBobTime.current = 0;
    }

    // --- Collision detection and movement ---
    const moveVector = new THREE.Vector3(velocity.current.x * dt, 0, velocity.current.z * dt);
    const moveLength = moveVector.length();

    if (moveLength > 0.001) {
      const moveDir = moveVector.clone().normalize();
      raycaster.set(camera.position, moveDir);
      raycaster.far = COLLISION_DISTANCE + moveLength;

      const intersects = raycaster.intersectObjects(scene.children, true);
      const blocked = intersects.some((hit) => hit.distance < COLLISION_DISTANCE + moveLength);

      if (!blocked) {
        camera.position.add(moveVector);
      } else {
        // Stop velocity on collision
        velocity.current.x = 0;
        velocity.current.z = 0;
      }
    }
  });

  return (
    <PointerLockControls
      ref={controlsRef}
      onLock={handleLock}
      onUnlock={handleUnlock}
    />
  );
}

export function Controls({ mode, realismMode = true, onPointerLockChange }: ControlsProps): JSX.Element {
  return (
    <>
      <HumanReference />
      {mode === 'orbit' ? (
        <OrbitControlsWithKeys />
      ) : (
        <WalkControls realismMode={realismMode} onPointerLockChange={onPointerLockChange} />
      )}
    </>
  );
}
