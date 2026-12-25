"use client";
import React from "react";
type Props={children:React.ReactNode;title:string};type State={failed:boolean};
export default class ErrorBoundary extends React.Component<Props,State>{state:State={failed:false};static getDerivedStateFromError(){return{failed:true};}render(){if(this.state.failed)return <div className="error-boundary"><div><strong>{this.props.title} hit a snag.</strong><br/>The rest of Pilot is still available.<br/><button onClick={()=>this.setState({failed:false})}>Try this panel again</button></div></div>;return this.props.children;}}
