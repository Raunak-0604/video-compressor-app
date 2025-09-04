import React, { useState } from 'react';

// Main App component
const App = () => {
  const [videoFile, setVideoFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [compressedVideoUrl, setCompressedVideoUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    setVideoFile(event.target.files ? event.target.files[0] : null);
    setCompressedVideoUrl(null);
    setError(null);
  };

  const handleUpload = async () => {
    if (!videoFile) {
      setError('Please select a video file first.');
      return;
    }

    setLoading(true);
    setError(null);
    setCompressedVideoUrl(null);

    const formData = new FormData();
    formData.append('file', videoFile);

    try {
      const response = await fetch('http://localhost:8000/compress/', {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const result = await response.json();
      if (result.compressed_video_url) {
        setCompressedVideoUrl(result.compressed_video_url);
      } else {
        setError('Compression failed. Please try again.');
      }
    } catch (e) {
      setError('An error occurred during upload. Please check your backend.');
      console.error('Upload Error:', e);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-900 text-white flex items-center justify-center p-4">
      <div className="bg-gray-800 p-8 rounded-2xl shadow-2xl w-full max-w-xl">
        <h1 className="text-4xl font-extrabold text-center text-transparent bg-clip-text bg-gradient-to-r from-purple-400 to-pink-600 mb-4">
          Video Compressor
        </h1>
        <p className="text-center text-gray-400 mb-8">
          Upload a video to reduce its file size.
        </p>

        {/* File Input and Button */}
        <div className="flex flex-col items-center mb-6">
          <label
            htmlFor="video-upload"
            className="flex flex-col items-center justify-center w-full h-48 border-2 border-dashed border-gray-600 rounded-lg cursor-pointer bg-gray-700 hover:bg-gray-600 transition-colors"
          >
            <div className="flex flex-col items-center justify-center pt-5 pb-6">
              <svg
                className="w-10 h-10 mb-3 text-gray-400"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
                xmlns="http://www.w3.org/2000/svg"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="2"
                  d="M7 16a4 4 0 01-4-4v-1a4 4 0 014-4h14a4 4 0 014 4v1a4 4 0 01-4 4H7z"
                ></path>
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="2"
                  d="M16 17v-1.5m0 0a4 4 0 00-4-4h-2a4 4 0 00-4 4v1.5m4 0l-2 2m2-2l2 2"
                ></path>
              </svg>
              <p className="mb-2 text-sm text-gray-500">
                <span className="font-semibold">Click to upload</span> or drag and drop
              </p>
              <p className="text-xs text-gray-500">{videoFile ? videoFile.name : 'MP4, MOV, AVI'}</p>
            </div>
            <input
              id="video-upload"
              type="file"
              className="hidden"
              accept="video/mp4,video/mov,video/avi"
              onChange={handleFileChange}
            />
          </label>
        </div>

        <button
          onClick={handleUpload}
          disabled={loading || !videoFile}
          className={`w-full py-3 rounded-lg font-semibold transition-colors ${
            loading || !videoFile
              ? 'bg-gray-600 cursor-not-allowed'
              : 'bg-gradient-to-r from-purple-500 to-pink-500 hover:from-purple-600 hover:to-pink-600'
          }`}
        >
          {loading ? 'Compressing...' : 'Compress Video'}
        </button>

        {/* Status and Results */}
        <div className="mt-6 text-center">
          {error && (
            <div className="bg-red-500 p-3 rounded-lg text-white">
              {error}
            </div>
          )}

          {compressedVideoUrl && (
            <div className="bg-green-500 p-3 rounded-lg text-white break-words">
              Video compressed successfully!{' '}
              <a
                href={`http://localhost:8000/${compressedVideoUrl}`}
                target="_blank"
                rel="noopener noreferrer"
                className="font-bold underline hover:text-green-800 transition-colors"
              >
                Download here
              </a>
            </div>
          )}
        </div>

      </div>
    </div>
  );
};

export default App;
