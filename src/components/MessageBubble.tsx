"use client";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { ChatMessage } from "@/types/pilot";
export default function MessageBubble({message,onPin,onSource,accountName}:{message:ChatMessage;onPin:(text:string)=>void;onSource:(id?:string)=>void;accountName:string}){
 if(message.role==="user")return <div className="message-row"><span className="message-avatar user">RS</span><div className="message-body"><div className="message-meta"><strong>You</strong><span>{message.created_at}</span></div><div className="user-bubble">{message.content}</div></div></div>;
 return <div className="message-row"><span className="message-avatar">p</span><div className="message-body"><div className="message-meta"><strong>Pilot</strong><span>{message.created_at}</span></div><div className="message-content"><ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown></div>{message.abstained&&<div className="abstention">{"Not found in "+accountName+"’s recorded memory — no date assumed."}</div>}{!!message.sources?.length&&<div className="source-list">{message.sources.map((source,i)=><button key={source.label+i} className="source-pill" onClick={()=>onSource(source.fact_id)}>↗ {source.label}</button>)}</div>}<div className="message-tools"><button onClick={()=>void navigator.clipboard?.writeText(message.content)}>Copy</button><button onClick={()=>onPin(message.content)}>＋ Pin to client memory</button></div></div></div>;
}
