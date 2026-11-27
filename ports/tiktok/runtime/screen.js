"use strict";

function createscreen(host) {
    const context = host.screen.getContext("2d");
    if (!context) {
        throw new Error("Canvas 2D context unavailable");
    }

    function draw(report, contacts) {
        const size = host.metrics();
        context.setTransform(size.ratio, 0, 0, size.ratio, 0, 0);
        context.fillStyle = "#15191f";
        context.fillRect(0, 0, size.width, size.height);
        context.fillStyle = "#ffffff";
        context.font = "20px sans-serif";
        context.fillText("Cut the Rope DX", 20, 34);
        context.font = "15px sans-serif";
        context.fillText("Runtime checks", 20, 60);
        let y = 88;
        for (const [name, result] of Object.entries(report.checks)) {
            context.fillStyle = result.status === "pass" ? "#89dba5" : "#f0cc83";
            context.fillText(`${name}: ${result.status}`, 20, y);
            y += 22;
        }
        const managed = report.checks.managed;
        if (managed && (managed.error || managed.stage)) {
            const details = managed.error || managed.stage;
            for (const line of String(details).split("\n").slice(0, 4)) {
                for (let offset = 0; offset < line.length; offset += 38) {
                    context.fillText(line.slice(offset, offset + 38), 20, y);
                    y += 20;
                }
            }
        }
        context.fillStyle = "#ffffff";
        context.fillText("Touch and drag to test input", 20, y + 12);
        for (const point of contacts.values()) {
            context.beginPath();
            context.arc(point.x, point.y, 14, 0, Math.PI * 2);
            context.fillStyle = "#89dba5";
            context.fill();
        }
    }

    return {draw};
}

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {createscreen};
