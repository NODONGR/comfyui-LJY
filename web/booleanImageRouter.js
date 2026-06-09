import { app } from "../../scripts/app.js";

const NODE_NAME = "BooleanImageRouter";

function imageInputs(node) {
    return (node.inputs || []).filter((i) => i.name && i.name.startsWith("image"));
}
function imageOutputs(node) {
    return (node.outputs || []).filter((o) => o.name && o.name.startsWith("image"));
}

// 연결된 입력 수에 맞춰 입력/출력 소켓을 늘리거나 줄인다.
// 항상 끝에 빈 입력 슬롯 1개를 남겨서 다음 연결을 받을 수 있게 한다.
function reconfigure(node) {
    if (node.__busy) return;
    node.__busy = true;
    try {
        // GROW: 마지막 이미지 입력이 연결되어 있으면 입력/출력 쌍을 추가
        let guard = 0;
        while (guard++ < 200) {
            const ins = imageInputs(node);
            const last = ins[ins.length - 1];
            if (last && last.link != null) {
                const n = ins.length + 1;
                node.addInput("image" + n, "IMAGE");
                node.addOutput("image" + n, "IMAGE");
            } else {
                break;
            }
        }

        // SHRINK: 끝쪽 빈 입력이 2개 이상이면 1개만 남기고 제거 (출력도 같이)
        guard = 0;
        while (guard++ < 200) {
            const ins = imageInputs(node);
            if (ins.length <= 1) break;
            const last = ins[ins.length - 1];
            const prev = ins[ins.length - 2];
            const lastEmpty = last && last.link == null;
            const prevEmpty = prev && prev.link == null;
            if (lastEmpty && prevEmpty) {
                const outs = imageOutputs(node);
                const o = outs[outs.length - 1];
                // 끝 출력이 사용 중이면 어긋남 방지를 위해 멈춘다
                if (o && o.links && o.links.length > 0) break;
                node.removeInput(node.inputs.indexOf(last));
                if (o) node.removeOutput(node.outputs.indexOf(o));
            } else {
                break;
            }
        }

        const sz = node.computeSize();
        if (sz[0] < node.size[0]) sz[0] = node.size[0];
        node.setSize(sz);
    } finally {
        node.__busy = false;
    }
}

app.registerExtension({
    name: "comfyui.filenameloader.BooleanImageRouter",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== NODE_NAME) return;

        const onNodeCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const r = onNodeCreated ? onNodeCreated.apply(this, arguments) : undefined;
            // 정적으로 선언된 32개 슬롯을 1개 + 여분으로 정리
            reconfigure(this);
            return r;
        };

        const onConnectionsChange = nodeType.prototype.onConnectionsChange;
        nodeType.prototype.onConnectionsChange = function () {
            const r = onConnectionsChange ? onConnectionsChange.apply(this, arguments) : undefined;
            reconfigure(this);
            return r;
        };
    },
});
