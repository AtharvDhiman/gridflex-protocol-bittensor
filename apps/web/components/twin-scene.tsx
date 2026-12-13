"use client";
import { Canvas, useFrame } from "@react-three/fiber";
import { Line, OrbitControls } from "@react-three/drei";
import { useEffect, useRef } from "react";
import { Vector3, type Mesh } from "three";

const spots:[number,number,number][]=[[-4,0,0],[-1,0,-2],[-1,0,2],[2,0,-2],[4,0,-.5],[2,0,1.6],[4,0,2.2]];
const titles=["Substation","Commercial","Residential","Industrial","Solar farm","Battery","EV charging"];
const heights=[.75,1.85,1.15,1.05,.29,.57,.4];

function Pulse({end,amount,index}:{end:Vector3;amount:number;index:number}){
  const ref=useRef<Mesh>(null),flow=useRef(0);
  useFrame((state,dt)=>{
    if(!ref.current)return;
    if(!matchMedia("(prefers-reduced-motion: reduce)").matches)flow.current=(flow.current+dt*(.24+Math.min(1,Math.abs(amount)/100)))%1;
    const replay=(flow.current+index*.17)%1;
    ref.current.position.copy(end).multiplyScalar(amount<0?1-replay:replay);
    ref.current.position.y=.17+.02*Math.sin(state.clock.elapsedTime*2);
  });
  return <mesh ref={ref}><sphereGeometry args={[.074,10,10]}/><meshBasicMaterial color={amount<0?"#a8c4a0":"#f9d177"}/></mesh>;
}
export function TwinScene({values,outage,selected,onSelect,onUnavailable}:{values:number[];outage:boolean;selected:string;
  onSelect:(name:string)=>void;onUnavailable:()=>void}){
  useEffect(()=>{
    const test=document.createElement("canvas");
    const context=test.getContext("webgl2");
    if(!context)onUnavailable();else context.getExtension("WEBGL_lose_context")?.loseContext();
  },[onUnavailable]);
  return <Canvas dpr={[1,1.35]} camera={{position:[8,7,10],fov:37}} fallback={<div className="twin-loading">Select 2D to view asset flows.</div>}>
    <color attach="background" args={["#100c08"]}/><ambientLight intensity={1.75}/>
    <directionalLight position={[5,7,3]} intensity={2.15} color="#fff1d0"/>
    <mesh position={[0,-.2,0]} rotation={[-Math.PI/2,0,0]}><planeGeometry args={[15,12]}/><meshStandardMaterial color="#251a11"/></mesh>
    <gridHelper args={[14,28,"#704e2d","#473220"]} position={[0,-.18,0]}/>
    <mesh position={[0,.07,0]}><cylinderGeometry args={[.6,.8,.14,8]}/><meshStandardMaterial color="#d99d4b" emissive="#7a451d" emissiveIntensity={.27}/></mesh>
    {spots.map(([x,,z],i)=>{
      const active=selected===titles[i],color=i===0&&outage?"#d56c5a":i===4?"#575d60":active?"#dba956":"#825f3c";
      const height=heights[i],end=new Vector3(x,.17,z),amount=values[i]??0;
      return <group key={titles[i]}>
        <Line points={[[0,.04,0],[x,.04,z]]} color={amount>0?"#a77941":"#4b4032"} lineWidth={active?2:1}/>
        {Math.abs(amount)>.01&&<Pulse end={end} amount={i===0||i===4?-amount:amount} index={i}/>}
        <mesh position={[x,height*.5,z]} onClick={event=>{event.stopPropagation();onSelect(titles[i]);}}>
          <boxGeometry args={[i===4?1.45:1.12,height,i===4?1.32:1.03]}/>
          <meshStandardMaterial color={color} emissive={active?"#542a0f":"#110a06"} emissiveIntensity={active?.45:.18} roughness={.65}/>
        </mesh>
        {[0,1,2].map(row=><mesh key={row} position={[x-.32+row*.32,height+.015,z]}>
          <boxGeometry args={[.13,.055,.79]}/><meshStandardMaterial color={i===4?"#9aabaf":"#e4bf76"}/>
        </mesh>)}
      </group>;
    })}
    <OrbitControls minPolarAngle={.35} maxPolarAngle={1.38} minDistance={5} maxDistance={21} enableDamping/>
  </Canvas>;
}
