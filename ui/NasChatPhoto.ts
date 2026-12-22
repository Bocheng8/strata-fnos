const acceptedTypes = ['image/png', 'image/jpeg', 'image/webp'];
const nativePhoto = /\.hei[cf]$/i;
const unsupported = 'Attach a PNG, JPEG or WebP picture. Other images can be opened in preview.';
const tooLarge = 'Choose a picture smaller than 2 MB.';

async function detectedType(file: File): Promise<string> {
    const bytes = new Uint8Array(await file.slice(0, 12).arrayBuffer());
    const tag = (offset: number, length: number) => String.fromCharCode(...bytes.subarray(offset, offset + length));
    if (bytes[0] === 137 && tag(1, 7) === 'PNG\r\n\x1a\n') return 'image/png';
    if (bytes[0] === 255 && bytes[1] === 216 && bytes[2] === 255) return 'image/jpeg';
    if (tag(0, 4) === 'RIFF' && tag(8, 4) === 'WEBP') return 'image/webp';
    return '';
}

export async function prepareNasChatPhoto(file: File, limit = 2 * 1024 * 1024): Promise<File> {
    const type = await detectedType(file);
    if (acceptedTypes.includes(type) && file.size <= limit) {
        return file.type === type ? file : new File([file], file.name, { type, lastModified: file.lastModified });
    }
    if (!type && !nativePhoto.test(file.name) && !/^image\/hei[cf](?:-sequence)?$/i.test(file.type)) throw new Error(unsupported);

    const url = URL.createObjectURL(type && file.type !== type ? file.slice(0, file.size, type) : file);
    const image = new Image();
    try {
        await new Promise<void>((resolve, reject) => {
            image.onload = () => resolve();
            image.onerror = () => reject(new Error(unsupported));
            image.src = url;
        });
        let scale = Math.min(1, 2048 / Math.max(image.naturalWidth, image.naturalHeight));
        const canvas = document.createElement('canvas');
        const context = canvas.getContext('2d', { alpha: false });
        if (!context) throw new Error(unsupported);
        for (const quality of [0.9, 0.9, 0.75, 0.75, 0.75]) {
            canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
            canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
            context.fillStyle = '#fff';
            context.fillRect(0, 0, canvas.width, canvas.height);
            context.drawImage(image, 0, 0, canvas.width, canvas.height);
            const jpeg = await new Promise<Blob | null>(resolve => canvas.toBlob(resolve, 'image/jpeg', quality));
            if (jpeg && jpeg.size <= limit) {
                return new File([jpeg], file.name.replace(/\.[a-z0-9]+$/i, '') + '.jpg', { type: 'image/jpeg' });
            }
            scale *= 0.75;
        }
        throw new Error(tooLarge);
    } finally {
        URL.revokeObjectURL(url);
    }
}
