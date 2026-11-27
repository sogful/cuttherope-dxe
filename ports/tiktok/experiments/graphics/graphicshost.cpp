#include <emscripten.h>

extern "C"
{

EMSCRIPTEN_KEEPALIVE
int creategraphics(void)
{
    return EM_ASM_INT({
        var canvas = globalThis.ctrdxgraphicscanvas;
        if (!canvas) {
            return 0;
        }
        var context = canvas.getContext("webgl2", {
            alpha: true, depth: true, stencil: true,
            antialias: false, premultipliedAlpha: true,
            preserveDrawingBuffer: true
        });
        if (!context) {
            return 0;
        }
        var handle = GL.registerContext(context, {
            majorVersion: 2, minorVersion: 0,
            enableExtensionsByDefault: 1,
            alpha: 1, depth: 1, stencil: 8,
            antialias: 0, premultipliedAlpha: 1,
            preserveDrawingBuffer: 1
        });
        if (!handle) {
            return 0;
        }
        GL.makeContextCurrent(handle);
        globalThis.ctrdxgraphicscontext = context;
        return handle;
    });
}

/*//////////////////////////////////////////////////////////////////////*/

EMSCRIPTEN_KEEPALIVE
int graphicswidth(void)
{
    return EM_ASM_INT({return globalThis.ctrdxgraphicscanvas.width;});
}

EMSCRIPTEN_KEEPALIVE
int graphicsheight(void)
{
    return EM_ASM_INT({return globalThis.ctrdxgraphicscanvas.height;});
}

EMSCRIPTEN_KEEPALIVE
int verifygraphics(void)
{
    return EM_ASM_INT({
        var context = globalThis.ctrdxgraphicscontext;
        var pixel = new Uint8Array(4);
        context.readPixels(20, globalThis.ctrdxgraphicscanvas.height - 20,
            1, 1, context.RGBA, context.UNSIGNED_BYTE, pixel);
        var error = context.getError();
        globalThis.ctrdxgraphicsresult = ({pixel: Array.from(pixel), error: error});
        console.log("ctrdx-skia-readback " + JSON.stringify(globalThis.ctrdxgraphicsresult));
        return error === 0 && Math.abs(pixel[0] - 226) <= 1
            && Math.abs(pixel[1] - 70) <= 1 && Math.abs(pixel[2] - 63) <= 1
            && pixel[3] === 255 ? 1 : 0;
    });
}

}
