#!/usr/bin/env python3
"""
PaperNarrate - Research Paper to Video Converter
Converts academic PDF papers into narrated video presentations using open-source TTS
"""

import argparse
import json
import os
import sys
import logging
import subprocess
import tempfile
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cairo
from PIL import Image
import xml.etree.ElementTree as ET


class PiperTTSGenerator:
    """Piper TTS integration for generating narration and timing metadata"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.voice_model = config.get('piper', {}).get('voice_model', 'en_US-lessac-medium')
        self.model_path = config.get('piper', {}).get('model_path', './models/')
        self.temp_dir = Path(config.get('processing', {}).get('temp_dir', '/tmp/papernarrate'))
        self.logger = logging.getLogger(__name__)
        
        # Ensure model files exist
        self._check_model_availability()
    
    def _check_model_availability(self):
        """Check if Piper TTS models are available"""
        model_file = Path(self.model_path) / f"{self.voice_model}.onnx"
        config_file = Path(self.model_path) / f"{self.voice_model}.onnx.json"
        
        if not model_file.exists() or not config_file.exists():
            self.logger.warning(f"Model files not found for {self.voice_model}")
            self.logger.info("Downloading default model...")
            self._download_default_model()
    
    def _download_default_model(self):
        """Download default Piper TTS model if not available"""
        model_dir = Path(self.model_path)
        model_dir.mkdir(parents=True, exist_ok=True)
        
        base_url = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium"
        model_file = f"en_US-lessac-medium.onnx"
        config_file = f"en_US-lessac-medium.onnx.json"
        
        # Download model file
        cmd_model = [
            "wget", "-O", str(model_dir / model_file),
            f"{base_url}/{model_file}?download=true"
        ]
        
        # Download config file
        cmd_config = [
            "wget", "-O", str(model_dir / config_file), 
            f"{base_url}/{config_file}?download=true"
        ]
        
        try:
            subprocess.run(cmd_model, check=True)
            subprocess.run(cmd_config, check=True)
            self.logger.info("Default model downloaded successfully")
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Failed to download model: {e}")
            raise
    
    def generate_speech_with_timing(self, text: str, section_name: str) -> Tuple[str, List[Dict]]:
        """Generate speech audio and extract timing information"""
        if not text or len(text.strip()) < 5:
            return None, []
        
        # Generate audio file
        audio_file = self.temp_dir / f"{section_name}_audio.wav"
        
        # Run Piper TTS
        model_file = Path(self.model_path) / f"{self.voice_model}.onnx"
        
        cmd = [
            "piper",
            "--model", str(model_file),
            "--output_file", str(audio_file)
        ]
        
        try:
            process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            stdout, stderr = process.communicate(input=text)
            
            if process.returncode != 0:
                self.logger.error(f"Piper TTS failed: {stderr}")
                return None, []
            
            # Generate timing metadata using sentence boundary detection
            timing_data = self._generate_timing_metadata(text, audio_file)
            
            self.logger.info(f"Generated audio for {section_name}: {audio_file}")
            return str(audio_file), timing_data
            
        except Exception as e:
            self.logger.error(f"Error generating speech: {e}")
            return None, []
    
    def _generate_timing_metadata(self, text: str, audio_file: Path) -> List[Dict]:
        """Generate timing metadata by analyzing sentence boundaries"""
        # Get audio duration using ffprobe
        duration = self._get_audio_duration(audio_file)
        if not duration:
            return []
        
        # Split text into sentences
        sentences = self._split_into_sentences(text)
        if not sentences:
            return []
        
        # Estimate timing based on character count and total duration
        timing_data = []
        total_chars = sum(len(s) for s in sentences)
        current_time = 0
        
        for i, sentence in enumerate(sentences):
            # Estimate duration based on character proportion
            char_ratio = len(sentence) / total_chars
            sentence_duration = duration * char_ratio
            
            timing_data.append({
                'type': 'sentence',
                'value': sentence.strip(),
                'time': int(current_time * 1000),  # Convert to milliseconds
                'end_time': int((current_time + sentence_duration) * 1000)
            })
            
            current_time += sentence_duration
        
        return timing_data
    
    def _get_audio_duration(self, audio_file: Path) -> Optional[float]:
        """Get audio file duration using ffprobe"""
        cmd = [
            "ffprobe", "-v", "quiet", "-show_entries", 
            "format=duration", "-of", "csv=p=0", str(audio_file)
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            return float(result.stdout.strip())
        except (subprocess.CalledProcessError, ValueError) as e:
            self.logger.error(f"Failed to get audio duration: {e}")
            return None
    
    def _split_into_sentences(self, text: str) -> List[str]:
        """Split text into sentences using simple regex"""
        # Simple sentence splitting - can be improved with NLTK
        sentences = re.split(r'[.!?]+\s+', text)
        return [s.strip() for s in sentences if s.strip()]
    
    def create_subtitles_from_timing(self, timing_data: List[Dict], section_name: str) -> str:
        """Create SRT subtitle file from timing data"""
        if not timing_data:
            return None
        
        srt_file = self.temp_dir / f"{section_name}_subtitles.srt"
        
        with open(srt_file, 'w') as f:
            for i, timing in enumerate(timing_data, 1):
                start_time = self._ms_to_srt_time(timing['time'])
                end_time = self._ms_to_srt_time(timing['end_time'])
                
                f.write(f"{i}\n")
                f.write(f"{start_time} --> {end_time}\n")
                f.write(f"{timing['value']}\n\n")
        
        return str(srt_file)
    
    def _ms_to_srt_time(self, milliseconds: int) -> str:
        """Convert milliseconds to SRT time format"""
        seconds = milliseconds // 1000
        ms = milliseconds % 1000
        minutes = seconds // 60
        seconds = seconds % 60
        hours = minutes // 60
        minutes = minutes % 60
        
        return f"{hours:02d}:{minutes:02d}:{seconds:02d},{ms:03d}"


class PaperVideoGenerator:
    """Main class for converting PDF papers to videos with Piper TTS"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config = self.load_config(config_path)
        self.temp_dir = Path(self.config['processing']['temp_dir'])
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize Piper TTS generator
        self.tts_generator = PiperTTSGenerator(self.config)
        
        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)
    
    def load_config(self, config_path: Optional[str]) -> Dict:
        """Load configuration from JSON file"""
        default_config = {
            "video": {
                "output_resolution": "1920x1080",
                "frame_rate": 30,
                "codec": "libx264",
                "crf": 23,
                "preset": "medium",
                "gop_size": 60
            },
            "audio": {
                "sample_rate": 22050,  # Common Piper TTS sample rate
                "codec": "aac",
                "bitrate": "128k"
            },
            "animation": {
                "figure_duration": 3.0,
                "transition_duration": 0.5,
                "zoom_factor": 1.2,
                "pan_speed": 0.1
            },
            "piper": {
                "voice_model": "en_US-lessac-medium",
                "model_path": "./models/",
                "quality": "medium",
                "speaker_id": 0,
                "noise_scale": 0.667,
                "length_scale": 1.0
            },
            "processing": {
                "parallel_jobs": 4,
                "temp_dir": "/tmp/papernarrate",
                "cleanup": True
            }
        }
        
        if config_path and os.path.exists(config_path):
            with open(config_path, 'r') as f:
                user_config = json.load(f)
                # Merge with defaults
                for section, settings in user_config.items():
                    if section in default_config:
                        default_config[section].update(settings)
                    else:
                        default_config[section] = settings
        
        return default_config
    
    def extract_pdf_layout(self, pdf_path: str) -> Dict:
        """Extract layout and content from PDF using Poppler"""
        self.logger.info(f"Extracting layout from {pdf_path}")
        
        # Convert PDF to XML for layout analysis
        xml_path = self.temp_dir / "layout.xml"
        
        cmd = [
            "pdftohtml", 
            "-xml", 
            "-noframes", 
            "-stdout",
            pdf_path
        ]
        
        try:
            with open(xml_path, 'w') as f:
                subprocess.run(cmd, stdout=f, check=True)
            
            # Parse XML to extract sections
            return self.parse_xml_layout(xml_path)
            
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Failed to extract PDF layout: {e}")
            raise
    
    def parse_xml_layout(self, xml_path: str) -> Dict:
        """Parse XML layout to identify paper sections"""
        tree = ET.parse(xml_path)
        root = tree.getroot()
        
        sections = {
            'title': {'text': '', 'bbox': None, 'font_size': 0},
            'abstract': {'text': '', 'bbox': None, 'font_size': 0},
            'figures': [],
            'conclusions': {'text': '', 'bbox': None, 'font_size': 0},
            'references': {'text': '', 'bbox': None, 'font_size': 0}
        }
        
        # Extract text elements with positions and font sizes
        text_elements = []
        for page in root.findall('.//page'):
            for text in page.findall('.//text'):
                if text.text and text.text.strip():
                    bbox = {
                        'left': float(text.get('left', 0)),
                        'top': float(text.get('top', 0)),
                        'width': float(text.get('width', 0)),
                        'height': float(text.get('height', 0))
                    }
                    font_size = float(text.get('font', '12').split(',')[-1] if ',' in text.get('font', '12') else '12')
                    
                    text_elements.append({
                        'text': text.text.strip(),
                        'bbox': bbox,
                        'font_size': font_size
                    })
        
        # Sort by font size to identify title (largest text)
        text_elements.sort(key=lambda x: x['font_size'], reverse=True)
        
        # Classify sections based on heuristics
        if text_elements:
            # Title is likely the largest text near the top
            title_candidate = text_elements[0]
            if title_candidate['bbox']['top'] < 200:  # Near top of page
                sections['title'] = title_candidate
        
        # Look for section keywords
        for element in text_elements:
            text_lower = element['text'].lower()
            if any(keyword in text_lower for keyword in ['abstract', 'summary']):
                sections['abstract'] = element
            elif any(keyword in text_lower for keyword in ['conclusion', 'discussion']):
                sections['conclusions'] = element
            elif any(keyword in text_lower for keyword in ['reference', 'bibliography']):
                sections['references'] = element
        
        # Extract figure elements
        for page in root.findall('.//page'):
            for img in page.findall('.//image'):
                bbox = {
                    'left': float(img.get('left', 0)),
                    'top': float(img.get('top', 0)),
                    'width': float(img.get('width', 0)),
                    'height': float(img.get('height', 0))
                }
                sections['figures'].append({
                    'src': img.get('src', ''),
                    'bbox': bbox
                })
        
        return sections
    
    def render_pdf_pages(self, pdf_path: str) -> List[str]:
        """Render PDF pages as PNG images using Cairo"""
        self.logger.info("Rendering PDF pages to images")
        
        page_images = []
        output_pattern = str(self.temp_dir / "page_%03d.png")
        
        cmd = [
            "pdftocairo",
            "-png",
            "-r", "300",  # 300 DPI for high quality
            pdf_path,
            str(self.temp_dir / "page")
        ]
        
        try:
            subprocess.run(cmd, check=True)
            
            # Find generated page images
            for img_file in sorted(self.temp_dir.glob("page-*.png")):
                page_images.append(str(img_file))
            
            return page_images
            
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Failed to render PDF pages: {e}")
            raise
    
    def create_figure_animations(self, figures: List[Dict], page_images: List[str]) -> List[str]:
        """Create animated sequences for each figure using FFmpeg"""
        animated_clips = []
        
        for i, figure in enumerate(figures):
            if not figure.get('bbox'):
                continue
                
            # Create zoom/pan animation for this figure
            bbox = figure['bbox']
            input_image = page_images[0] if page_images else None
            
            if not input_image:
                continue
            
            output_clip = self.temp_dir / f"figure_{i:03d}.mp4"
            
            # Calculate zoom and pan parameters
            zoom_factor = self.config['animation']['zoom_factor']
            duration = self.config['animation']['figure_duration']
            
            # FFmpeg zoompan filter
            zoompan_filter = (
                f"zoompan=z='min(zoom+0.0015,{zoom_factor})'"
                f":x='iw/2-(iw/zoom/2)'"
                f":y='ih/2-(ih/zoom/2)'"
                f":d={int(duration * self.config['video']['frame_rate'])}"
                f":s={self.config['video']['output_resolution']}"
                f":fps={self.config['video']['frame_rate']}"
            )
            
            cmd = [
                "ffmpeg", "-y",
                "-loop", "1",
                "-i", input_image,
                "-vf", zoompan_filter,
                "-t", str(duration),
                "-c:v", self.config['video']['codec'],
                "-crf", str(self.config['video']['crf']),
                "-preset", self.config['video']['preset'],
                str(output_clip)
            ]
            
            try:
                subprocess.run(cmd, check=True, capture_output=True)
                animated_clips.append(str(output_clip))
                self.logger.info(f"Created animation for figure {i}")
            except subprocess.CalledProcessError as e:
                self.logger.warning(f"Failed to animate figure {i}: {e}")
        
        return animated_clips
    
    def generate_narration(self, sections: Dict) -> Dict[str, Dict]:
        """Generate narration audio for each section using Piper TTS"""
        self.logger.info("Generating narration with Piper TTS")
        
        results = {}
        
        for section_name, section_data in sections.items():
            if section_name == 'figures' or not section_data.get('text'):
                continue
            
            text = section_data['text']
            if len(text.strip()) < 10:  # Skip very short text
                continue
            
            # Generate speech and timing data
            audio_file, timing_data = self.tts_generator.generate_speech_with_timing(text, section_name)
            
            if audio_file and timing_data:
                subtitle_file = self.tts_generator.create_subtitles_from_timing(timing_data, section_name)
                
                results[section_name] = {
                    'audio_file': audio_file,
                    'subtitle_file': subtitle_file,
                    'timing_data': timing_data,
                    'duration': timing_data[-1]['end_time'] / 1000 if timing_data else 0
                }
                
                self.logger.info(f"Generated narration for {section_name}")
        
        return results
    
    def compose_final_video(self, video_clips: List[str], narration_results: Dict, 
                          output_path: str) -> None:
        """Compose final video with all elements using FFmpeg"""
        self.logger.info("Composing final video")
        
        # Create concat list for video clips
        concat_file = self.temp_dir / "concat_list.txt"
        with open(concat_file, 'w') as f:
            for clip in video_clips:
                f.write(f"file '{clip}'\n")
        
        # Concatenate video clips
        temp_video = self.temp_dir / "temp_video.mp4"
        
        cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_file),
            "-c", "copy",
            str(temp_video)
        ]
        
        try:
            subprocess.run(cmd, check=True)
            
            # Add audio if available
            if narration_results:
                # Use the first available audio (can be enhanced to mix multiple)
                first_audio = list(narration_results.values())[0]['audio_file']
                
                final_cmd = [
                    "ffmpeg", "-y",
                    "-i", str(temp_video),
                    "-i", first_audio,
                    "-c:v", "copy",
                    "-c:a", self.config['audio']['codec'],
                    "-shortest",
                    output_path
                ]
                
                subprocess.run(final_cmd, check=True)
            else:
                # No audio, just copy video
                os.rename(temp_video, output_path)
            
            self.logger.info(f"Final video saved to {output_path}")
            
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Failed to compose final video: {e}")
            raise
    
    def add_chapters(self, output_path: str, narration_results: Dict) -> None:
        """Add chapter metadata to the video"""
        self.logger.info("Adding chapter metadata")
        
        # Create chapters metadata file
        metadata_file = self.temp_dir / "chapters.txt"
        
        with open(metadata_file, 'w') as f:
            f.write(";FFMETADATA1\n")
            
            current_time = 0
            for section_name, section_data in narration_results.items():
                duration = int(section_data.get('duration', 5) * 1000)  # Convert to milliseconds
                
                f.write(f"[CHAPTER]\n")
                f.write(f"TIMEBASE=1/1000\n")
                f.write(f"START={current_time}\n")
                f.write(f"END={current_time + duration}\n")
                f.write(f"title={section_name.title()}\n")
                
                current_time += duration
        
        # Add chapters to video
        temp_output = output_path + ".temp.mp4"
        
        cmd = [
            "ffmpeg", "-y",
            "-i", output_path,
            "-i", str(metadata_file),
            "-map_metadata", "1",
            "-map_chapters", "1",
            "-c", "copy",
            temp_output
        ]
        
        try:
            subprocess.run(cmd, check=True)
            os.replace(temp_output, output_path)
            self.logger.info("Chapters added successfully")
        except subprocess.CalledProcessError as e:
            self.logger.warning(f"Failed to add chapters: {e}")
    
    def cleanup(self) -> None:
        """Clean up temporary files"""
        if self.config['processing']['cleanup']:
            import shutil
            shutil.rmtree(self.temp_dir, ignore_errors=True)
            self.logger.info("Cleaned up temporary files")
    
    def process_paper(self, pdf_path: str, output_path: str) -> None:
        """Main processing pipeline"""
        try:
            # Step 1: Extract PDF layout and sections
            sections = self.extract_pdf_layout(pdf_path)
            
            # Step 2: Render PDF pages as images
            page_images = self.render_pdf_pages(pdf_path)
            
            # Step 3: Create figure animations
            video_clips = self.create_figure_animations(sections['figures'], page_images)
            
            # Step 4: Generate narration with Piper TTS
            narration_results = self.generate_narration(sections)
            
            # Step 5: Compose final video
            self.compose_final_video(video_clips, narration_results, output_path)
            
            # Step 6: Add chapter metadata
            self.add_chapters(output_path, narration_results)
            
            self.logger.info(f"Successfully created video: {output_path}")
            
        except Exception as e:
            self.logger.error(f"Processing failed: {e}")
            raise
        finally:
            self.cleanup()


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="Convert research PDF papers to narrated videos using Piper TTS"
    )
    
    parser.add_argument(
        "input_pdf",
        help="Input PDF paper file"
    )
    
    parser.add_argument(
        "-o", "--output",
        default="paper_video.mp4",
        help="Output video file (default: paper_video.mp4)"
    )
    
    parser.add_argument(
        "-c", "--config",
        help="Configuration JSON file"
    )
    
    parser.add_argument(
        "--voice",
        default="en_US-lessac-medium",
        help="Piper TTS voice model (default: en_US-lessac-medium)"
    )
    
    parser.add_argument(
        "--resolution",
        default="1920x1080",
        help="Output video resolution (default: 1920x1080)"
    )
    
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging"
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    if not os.path.exists(args.input_pdf):
        print(f"Error: Input file '{args.input_pdf}' not found")
        sys.exit(1)
    
    try:
        generator = PaperVideoGenerator(args.config)
        
        # Override config with command line arguments
        if args.voice:
            generator.config['piper']['voice_model'] = args.voice
        if args.resolution:
            generator.config['video']['output_resolution'] = args.resolution
        
        generator.process_paper(args.input_pdf, args.output)
        print(f"Video generated successfully: {args.output}")
        
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()