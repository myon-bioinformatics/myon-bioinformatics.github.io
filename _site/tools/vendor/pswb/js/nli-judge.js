/* Optional local entailment judge. Importing this module does not fetch a model. */
import {workerClient} from "./async-task.js";

const TRANSFORMERS = "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1/dist/transformers.min.js";
const WASM = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.22.0-dev.20250409-89f8206ba4/dist/";
const MODEL = "MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli";
const REVISION = "0a71e92a985b6e1ad1828cf67ce9c459639c1dca";

export function createNliJudge() {
    let client;
    return {
        async score(question, hypotheses) {
            if (!Object.keys(hypotheses).length) return {};
            if (!client || client.closed) {
                client = workerClient(new Worker(import.meta.url, {type: "module"}), {timeoutMs: 180000});
            }
            const current = client;
            try {
                return await current.request([question, hypotheses]).promise;
            } catch (error) {
                current.close(error);
                throw error;
            }
        },
        close() { client?.close(); },
    };
}

async function loadJudge() {
    const {AutoTokenizer, AutoModelForSequenceClassification, env} = await import(TRANSFORMERS);
    env.allowLocalModels = false;
    // The ONNX export's bundled config and tokenizer are the ones used by TalkCompress.
    env.remotePathTemplate = "{model}/resolve/{revision}/onnx/";
    const wasm = env.backends.onnx.wasm;
    wasm.numThreads = 1;
    wasm.wasmPaths = WASM;
    const [tokenizer, model] = await Promise.all([
        AutoTokenizer.from_pretrained(MODEL, {revision: REVISION}),
        AutoModelForSequenceClassification.from_pretrained(MODEL, {revision: REVISION, subfolder: "", dtype: "fp32", device: "wasm"}),
    ]);
    const entailment = Object.entries(model.config.id2label).find(([, label]) => label.toLowerCase() === "entailment");
    if (!entailment) throw new Error("The judge has no entailment label");
    const index = Number(entailment[0]);
    return async (question, hypotheses) => {
        const pairs = Object.entries(hypotheses);
        const input = tokenizer(pairs.map(() => question), {
            text_pair: pairs.map(([, hypothesis]) => hypothesis),
            padding: true, truncation: true, max_length: 256,
        });
        const rows = (await model(input)).logits.tolist();
        return Object.fromEntries(pairs.map(([family], row) => {
            const logits = rows[row];
            const max = Math.max(...logits);
            const weights = logits.map(logit => Math.exp(logit - max));
            return [family, weights[index] / weights.reduce((sum, weight) => sum + weight, 0)];
        }));
    };
}

if (typeof WorkerGlobalScope !== "undefined" && self instanceof WorkerGlobalScope) {
    let judge;
    self.onmessage = async ({data: [id, question, hypotheses]}) => {
        try {
            const score = await (judge ??= loadJudge());
            self.postMessage([id, null, await score(question, hypotheses)]);
        } catch (error) {
            self.postMessage([id, String(error?.message ?? error)]);
        }
    };
}
