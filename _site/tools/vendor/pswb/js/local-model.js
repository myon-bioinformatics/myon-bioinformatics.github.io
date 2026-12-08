
/** The shared browser answer engine. Construction and warmRuntime() never open the model weights; warm() does, when the person said yes. */
export function createLocalModel(runtime, {
 importModule = url => import(url),
 fetchWasm = url => fetch(url),
 connection = () => globalThis.navigator?.connection,
} = {}){
 let llm=null,busy=false,warming=null;
 // Only a question, or warm(), loads the model; concurrent generation is already guarded by busy.
 const wasm=runtime.wllama+"wasm/wllama.wasm",lib=()=>importModule(runtime.wllama+"index.js"),
  load=async show=>{
    show("⏳ 🤖 llama.cpp…",{});             // show(text, gauge): {} at work, {value, max} how far — only while it loads
    const {Wllama}=await lib(),engine=new Wllama({default:wasm});
    try{
     await engine.loadModelFromUrl(runtime.model,{n_ctx:2048,progressCallback:({loaded,total})=>
      show(`⏳ 🤖 ${total?Math.round(100*loaded/total):0}% · ${Math.round(loaded/2**20)} / ${Math.round(total/2**20)} MB`,{value:loaded,max:total})});
    }catch(error){await engine.exit?.();throw error}
    return llm=engine;
  };
 // 🔧 tools {list, call}: first the model may call the advertised tools (call(name, arguments) → {result}); their results join the talk
 const QUIET={temperature:0.3,chat_template_kwargs:{enable_thinking:false}},
  roomy=()=>{const info=llm.getLoadedContextInfo?.()??{};return Math.min(info.n_ctx??0,info.n_ctx_train||info.n_ctx||0)>=2048};   // 🔧 tools need the room
 const generate=async(messages,show,limit=256,tools=null)=>{
  if(warming){show("⏳ 🔥 …",{});await warming.catch(()=>{})}   // 🔥 a question during warm() waits for it, then reads on from it
  if(busy)throw new Error("生成中です");
  busy=true;
  try{
   if(!llm)await load(show);
   let output="",tokens=0;
   const start=performance.now(),quiet={...QUIET};
   if(tools?.list.length&&roomy()){   // 🔧 a small model answers as before
    let message={};
    try{const first=await llm.createChatCompletion({messages,tools:tools.list,tool_choice:"auto",max_tokens:limit,...quiet});
     message=first.choices?.[0]?.message??{};tokens+=first.usage?.completion_tokens??0}catch{}   // ⏸ no tool pass: answer as before
    const calls=message.tool_calls??[];
    if(!calls.length&&message.content){output=message.content;show(output);return {output,tokens,seconds:(performance.now()-start)/1000,llm}}
    if(calls.length){messages=[...messages,{role:"assistant",content:message.content??"",tool_calls:calls}];
     for(const call of calls)messages.push({role:"tool",tool_call_id:call.id,content:(await tools.call(call.function.name,call.function.arguments)).result});
     Object.assign(quiet,{tools:tools.list,tool_choice:"none"})}
   }
   await llm.createChatCompletion({messages,max_tokens:limit,...quiet,stream:true,onData:chunk=>{
     output+=chunk.choices?.[0]?.delta?.content??"";tokens++;show(output);
    }});
   return {output,tokens,seconds:(performance.now()-start)/1000,llm};
  }finally{busy=false}
 };
 // Warming the runtime cannot invoke loadModelFromUrl, even when the browser has cached a model.
 const frugal=()=>{const line=connection();return !!line&&(line.saveData||/(^|-)[23]g$/.test(line.effectiveType||""))};
 let fetched=false;   // the code once: a hand that keeps moving near 💬 fetches nothing more
 generate.warmRuntime=()=>{if(!fetched&&!llm&&!busy&&!frugal()){fetched=true;lib().catch(()=>{});fetchWasm(wasm).catch(()=>{})}};
 generate.frugal=frugal;
 // 🔥 warm(messages, show, tools): what the first question would wait for, done ahead — the weights (show as for a question), then one token
 // of these messages, as the first pass of a question sends them: the llama.cpp context keeps the prompt it last read and reuses its common
 // start, so a question whose system prompt (and tools) begin the same reads only the rest. No data-saver check: the caller asked first.
 generate.warm=(messages,show=()=>{},tools=[])=>warming??=(async()=>{if(busy)return;busy=true;
  try{if(!llm)await load(show);await llm.createChatCompletion({messages,max_tokens:1,...QUIET,...(tools.length&&roomy()?{tools,tool_choice:"auto"}:{})})}
  finally{busy=false}})().finally(()=>{warming=null});
 return generate;
}
