"use strict";

const {request} = require("./resources.js");

async function loadassets(sdk, environment, files, remote = {}, progress = () => {}, preview = false) {
    const entries = Object.entries(remote);
    const paths = {};
    if (!entries.length) return paths;
    const filesystem = sdk.getFileSystemManager();
    const directory = `${sdk.env.USER_DATA_PATH}/ctrdxassets`;
    for (const [name, asset] of entries) {
        if (!/^(?:images|fonts|sounds|maps)\/[a-z0-9_/.-]+\.(?:webp|json|xml|ttf|otf|m4a|wav)$/i.test(name)
            || name.split("/").some(part => part === ".." || part === "." || !part)
            || !Object.hasOwn(files, name) || files[name] !== asset.bytes
            || !/^[a-f0-9]{64}$/.test(asset.sha256)
            || (!/^https:\/\/[a-z0-9.-]+(?::\d+)?\/[a-z0-9/._-]+$/i.test(asset.url)
                && !(preview && /^http:\/\/127\.0\.0\.1(?::\d+)?\/[a-z0-9/._-]+$/i.test(asset.url)))) {
            throw new Error(`Invalid remote asset receipt: ${name}`);
        }
    }
    try {
        filesystem.accessSync(directory);
    } catch {
        filesystem.mkdirSync(directory, true);
    }
    let completed = 0;
    let cached = 0;

    async function verify(filename, asset) {
        const result = await request(environment, (success, fail) => {
            filesystem.getFileInfo({filePath: filename, digestAlgorithm: "sha256", success, fail, complete() {}});
        }, 20000);
        return Number(result.size) === asset.bytes && result.digest === asset.sha256;
    }

    async function worker() {
        while (entries.length) {
            const [name, asset] = entries.shift();
            const filename = `${directory}/${asset.sha256}.${name.split(".").pop()}`;
            let valid = false;
            try {
                valid = await verify(filename, asset);
            } catch {}
            if (valid) {
                cached++;
            } else {
                const download = await request(environment, (success, fail) => {
                    sdk.downloadFile({url: asset.url, timeout: 60000, success, fail, complete() {}});
                }, 65000);
                if (download.statusCode !== 200 || !download.tempFilePath
                    || !await verify(download.tempFilePath, asset)) {
                    throw new Error(`Downloaded asset receipt mismatch: ${name}`);
                }
                await request(environment, (success, fail) => {
                    filesystem.copyFile({srcPath: download.tempFilePath, destPath: filename,
                        success, fail, complete() {}});
                }, 20000);
                if (!await verify(filename, asset)) throw new Error(`Cached asset receipt mismatch: ${name}`);
            }
            paths[name] = filename;
            progress({completed: ++completed, total: Object.keys(remote).length, cached});
        }
    }
    await Promise.all([worker(), worker()]);
    return paths;
}

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {loadassets};
