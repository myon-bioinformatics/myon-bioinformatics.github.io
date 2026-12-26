// 🗣️ Workshop narration as samples. Open JTalk (WASM) reads the published dictionary and the Mei voice.
const BASE = new URL("../vendor/speech/", import.meta.url);
const DIC = ["sys.dic", "matrix.bin", "char.bin", "unk.dic", "left-id.def", "right-id.def", "pos-id.def", "rewrite.def"];
let ready;

const gunzip = async buffer => {
  const stream = new Blob([buffer]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
};

const untar = bytes => {
  const files = new Map();
  const decoder = new TextDecoder();
  const field = (header, start, length) => decoder.decode(header.subarray(start, start + length)).replace(/\0.*$/, "");
  for (let offset = 0; offset + 512 <= bytes.length; ) {
    const header = bytes.subarray(offset, offset + 512);
    if (header.every(byte => byte === 0)) break;
    const name = field(header, 0, 100);
    const prefix = field(header, 345, 155);
    const path = prefix ? prefix + "/" + name : name;
    const size = Number.parseInt(field(header, 124, 12).trim(), 8) || 0;
    const type = header[156];
    offset += 512;
    if (type === 0 || type === 48) files.set(path.split("/").pop(), bytes.subarray(offset, offset + size));
    offset += Math.ceil(size / 512) * 512;
  }
  return files;
};

const fetchBytes = async name => {
  const response = await fetch(new URL(name, BASE));
  if (!response.ok) throw new Error(name);
  return new Uint8Array(await response.arrayBuffer());
};

const start = async () => {
  const [{createOpenJTalkModule}, packed, voice] = await Promise.all([
    import(new URL("openjtalk-wasm-wrapper.js", BASE)),
    fetchBytes("open_jtalk_dic_utf_8-1.11.tar.gz"),
    fetchBytes("mei_normal.htsvoice"),
  ]);
  const archive = untar(await gunzip(packed));
  const files = {};
  for (const name of DIC) {
    const data = archive.get(name);
    if (!data) throw new Error(name);
    files[name] = data;
  }
  const engine = await createOpenJTalkModule({locateFile: file => new URL(file, BASE).href});
  engine.configureMemory(files, voice);
  const spoken = new Map();
  return async text => {
    if (!spoken.has(text)) {
      const result = engine.synthesize(text, "{}");
      if (!result?.pcm?.length || !result.sampleRate) throw new Error(text);
      spoken.set(text, {pcm: Float32Array.from(result.pcm), sampleRate: result.sampleRate});
    }
    return spoken.get(text);
  };
};

export const loadSpeech = () => ready ??= start();

export const speechBuffer = (context, audio) => {
  const buffer = context.createBuffer(1, audio.pcm.length, audio.sampleRate);
  const channel = buffer.getChannelData(0);
  for (let index = 0; index < audio.pcm.length; index++) {
    channel[index] = Math.max(-1, Math.min(1, audio.pcm[index] / 32768));
  }
  return buffer;
};
