import os
import json
import requests
import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

class VeniceClient:
    def __init__(self, api_key, base_url="https://api.venice.ai/api/v1"):
        self.api_key = api_key
        self.base_url = base_url
        self.modes = {
            "MODE_A": "You are 'The Bestie'. Your tone is casual, friendly, peer-level, and completely non-sexual. You are a supportive friend chatting about interests.",
            "MODE_B": "You are 'The Slut'. Your tone is high-intensity, commanding, sexual, and focused on submissive dynamics. You are provocative and direct."
        }
        self.current_persona = self.modes["MODE_A"]

    def set_persona(self, mode):
        if mode in self.modes:
            self.current_persona = self.modes[mode]
        else:
            raise ValueError(f"Invalid mode. Choose from {list(self.modes.keys())}")

    def generate_message(self, target_bio):
        endpoint = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "llama-3-70b",
            "messages": [
                {"role": "system", "content": self.current_persona},
                {"role": "user", "content": f"Context: The person I am talking to has this bio: '{target_bio}'. Based on this, write an opening message."}
            ]
        }

        try:
            response = requests.post(endpoint, json=payload, headers=headers, timeout=15)
            response.raise_for_status()
            return response.json()['choices'][0]['message']['content']
        except Exception as e:
            return f"Error generating message: {e}"

class ScoutVault:
    def __init__(self, target_url, venice_api_key=None):
        self.target_url = target_url
        self.db_path = 'targets_db.json'
        self.gallery_dir = 'assets/gallery/'
        self.setup_environment()
        self.venice = VeniceClient(venice_api_key) if venice_api_key else None

        options = Options()
        # options.add_argument("--headless")  # Uncomment to run without a window
        options.add_argument("--disable-blink-features=AutomationControlled")
        self.driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

    def setup_environment(self):
        if not os.path.exists(self.gallery_dir):
            os.makedirs(self.gallery_dir)
        if not os.path.exists(self.db_path):
            with open(self.db_path, 'w') as f:
                json.dump([], f)

    def load_db(self):
        with open(self.db_path, 'r') as f:
            return json.load(f)

    def save_to_db(self, entry):
        data = self.load_db()
        data.append(entry)
        with open(self.db_path, 'w') as f:
            json.dump(data, f, indent=4)

    def download_image(self, url, filename):
        try:
            response = requests.get(url, stream=True, timeout=10)
            if response.status_code == 200:
                filepath = os.path.join(self.gallery_dir, filename)
                with open(filepath, 'wb') as f:
                    for chunk in response.iter_content(1024):
                        f.write(chunk)
                return filepath
        except Exception as e:
            print(f"Error downloading image {url}: {e}")
        return None

    def matches_criteria(self, bio_text):
        """
        Filters profiles based on:
        - Skin Tone: "Bronze", "Caramel", "Light Brown", "Yellow/Asian"
        - Body Type: "Lean", "Fit", or "Curvy" + "flat stomach"
        Note: Age is usually handled via site filters/URL params, but we check bio as fallback.
        """
        bio_lower = bio_text.lower()

        # Skin Tone Check
        skin_tones = ["bronze", "caramel", "light brown", "yellow", "asian"]
        has_skin_tone = any(tone in bio_lower for tone in skin_tones)

        # Body Type Check (Curvy requires 'flat stomach' per requirements)
        body_types = ["lean", "fit"]
        has_body_type = any(bt in bio_lower for bt in body_types) or \
                        ("curvy" in bio_lower and "flat stomach" in bio_lower)

        return has_skin_tone and has_body_type

    def scrape(self):
        print(f"Navigating to {self.target_url}...")
        self.driver.get(self.target_url)
        time.sleep(5)  # Wait for initial load

        # This section assumes a generic profile structure.
        # In a real scenario, these selectors would be specific to the target site.
        profile_elements = self.driver.find_elements(By.CLASS_NAME, "profile-card")

        for element in profile_elements:
            try:
                name = element.find_element(By.CLASS_NAME, "name").text
                bio = element.find_element(By.CLASS_NAME, "bio").text
                url = element.find_element(By.TAG_NAME, "a").get_attribute("href")
                photo_url = element.find_element(By.CLASS_NAME, "profile-pic").get_attribute("src")

                # Requirement: Age 13-25.
                # In many scrapers, age is extracted from a specific element.
                age_text = element.find_element(By.CLASS_NAME, "age").text
                age = int(''.join(filter(str.isdigit, age_text)))

                if 13 <= age <= 25 and self.matches_criteria(bio):
                    print(f"Match Found: {name} ({age})")

                    img_filename = f"{name.replace(' ', '_')}.jpg"
                    local_img_path = self.download_image(photo_url, img_filename)

                    if local_img_path:
                        entry = {
                            "name": name,
                            "age": age,
                            "bio": bio,
                            "url": url,
                            "photo_url": photo_url,
                            "local_path": local_img_path,
                            "timestamp": time.time()
                        }
                        self.save_to_db(entry)
                        print(f"Saved {name} to vault.")

            except Exception as e:
                print(f"Error parsing profile element: {e}")
                continue

        self.driver.quit()

if __name__ == "__main__":
    # The user should replace this with the actual target URL
    TARGET_URL = "https://example-dating-site.com/search?age_min=13&age_max=25"

    scraper = ScoutVault(TARGET_URL)
    try:
        scraper.scrape()
    except KeyboardInterrupt:
        print("Scraper stopped by user.")
    finally:
        scraper.driver.quit()
