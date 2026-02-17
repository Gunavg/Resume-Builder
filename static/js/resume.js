const preview = document.getElementById("preview");

function changeTemplate(){
  document.getElementById("template-style").href =
  "/static/css/" + template.value + ".css";
}

document.querySelectorAll("input,textarea,select").forEach(el=>{
  el.oninput = updatePreview;
});

function updatePreview(){
  preview.innerHTML = `
    <h1>${name.value}</h1>
    <p>${email.value}</p>
    <h3>Skills</h3><p>${skills.value}</p>
    <h3>Education</h3><p>${education.value}</p>
    <h3>Projects</h3><p>${projects.value}</p>
  `;
}

function saveResume(){
  const fd = new FormData();
  fd.append("name", name.value);
  fd.append("email", email.value);
  fd.append("skills", skills.value);
  fd.append("education", education.value);
  fd.append("projects", projects.value);
  fd.append("template", template.value);

  fetch("/save_resume",{method:"POST", body:fd})
  .then(r=>r.text())
  .then(()=>alert("Saved Successfully"));
}
document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('resumeForm');
    const preview = document.getElementById('livePreview');
    
    if (form && preview) {
        // Live preview update
        form.addEventListener('input', function() {
            updateLivePreview();
        });
        
        // Initial preview
        updateLivePreview();
    }
    
    function updateLivePreview() {
        const formData = new FormData(form);
        const data = Object.fromEntries(formData);
        
        // Update preview content dynamically
        const name = data.title || data.personal_info?.split('\n')[0] || 'Your Name';
        document.querySelector('.resume-name').textContent = name;
        
        // Update sections
        const sections = ['education', 'experience', 'skills', 'projects'];
        sections.forEach(section => {
            const textarea = form.elements[section];
            const previewSection = preview.querySelector(`[data-section="${section}"]`);
            if (previewSection && textarea) {
                previewSection.innerHTML = textarea.value.replace(/\n/g, '<br>');
            }
        });
    }
    
    // Auto-save draft every 30 seconds
    let saveTimeout;
    function autoSave() {
        clearTimeout(saveTimeout);
        saveTimeout = setTimeout(() => {
            // Could implement AJAX save here
            console.log('Auto-saving draft...');
        }, 30000);
    }
    
    if (form) {
        form.addEventListener('input', autoSave);
    }
});
