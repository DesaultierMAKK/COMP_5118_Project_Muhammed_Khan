import subprocess
import re
import os

def run_experiment(quality, use_desc, limit=50):
    cmd = [
        "python", "src/run_pipeline.py",
        "--model", "openai",
        "--limit", str(limit),
        "--name_quality", quality,
        "--use_descriptions", str(use_desc)
    ]
    
    print(f"Running: {' '.join(cmd)}")
    
    # Capture output
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.returncode != 0:
        print(f"Error running experiment {quality}/desc={use_desc}")
        print(result.stderr)
        return None, None
        
    # extract scores
    # "Exact Match Accuracy: 0.380"
    # "Execution Accuracy: 0.600"
    em = 0.0
    ex = 0.0
    
    for line in result.stdout.splitlines():
        if "Exact Match Accuracy:" in line:
            em = float(line.split(":")[1].strip())
        if "Execution Accuracy:" in line:
            ex = float(line.split(":")[1].strip())
            
    return em, ex

def main():
    qualities = ["clean", "obfuscated", "ambiguous"]
    descriptions = [0, 1]
    limit = 50 # Adjust as needed
    
    results = [] # list of (quality, desc, em, ex)
    
    print(f"Starting batch experiments (Limit={limit} per run)...")
    
    for q in qualities:
        for d in descriptions:
            em, ex = run_experiment(q, d, limit)
            if em is not None:
                results.append((q, d, em, ex))
                print(f"Result for {q}/d={d}: EM={em}, Exec={ex}")
            else:
                 results.append((q, d, "Error", "Error"))
                 
    # Generate Table
    md_table = "| Quality | Descriptions | Exact Match | Execution Accuracy |\n"
    md_table += "|---|---|---|---|\n"
    
    for r in results:
        q, d, em, ex = r
        desc_str = "Yes" if d else "No"
        em_str = f"{em:.3f}" if isinstance(em, float) else str(em)
        ex_str = f"{ex:.3f}" if isinstance(ex, float) else str(ex)
        md_table += f"| {q} | {desc_str} | {em_str} | {ex_str} |\n"
        
    print("\n Final Results:")
    print(md_table)
    
    os.makedirs("results", exist_ok=True)
    with open("results/summary_table.md", "w") as f:
        f.write("# Experiment Results\n\n")
        f.write(md_table)
        
if __name__ == "__main__":
    main()
