// jsdom draws nothing: a canvas has no 2D context there (the avatars and the pixel room skip drawing without one).
// Tests that run in node have no canvas at all.
if (typeof HTMLCanvasElement !== 'undefined') {
  HTMLCanvasElement.prototype.getContext = (() => null) as typeof HTMLCanvasElement.prototype.getContext
}

// jsdom's Blob has no `text()` yet (browsers do): read it with FileReader, which jsdom has.
if (typeof Blob !== 'undefined' && !Blob.prototype.text) {
  Blob.prototype.text = function text(this: Blob) {
    return new Promise<string>(resolve => {
      const reader = new FileReader()
      reader.onload = () => resolve(reader.result as string)
      reader.readAsText(this)
    })
  }
}
