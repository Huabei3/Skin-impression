import json, urllib.request, urllib.parse, time

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36'

dois = {
 '10.1007/s43621-026-04429-6': 'Systematic review of frugal digital health innovations in low-resource settings',
 '10.3390/s22041389': 'PPG EduKit',
 '10.3390/s23146628': 'Novel Multi-Parametric Sensor System',
 '10.3390/app14135704': 'The Impact of Contact Force on Signal Quality Indices',
 '10.3390/s24092692': 'Evaluating Vascular Depth-Dependent Changes',
 '10.3390/s25010099': 'Exploring Near- and Far-Field Effects',
 '10.1117/12.3001707': 'Evaluation of the impact of LED viewing angle',
 '10.1109/IECON49645.2022.9968674': 'Effect of the Transimpedance Amplifier Topology',
 '10.3390/s23156947': 'Anomaly Detection in Multi-Wavelength PPG',
 '10.3390/electronics13153097': 'A Taxonomy of Low-Power Techniques',
 '10.3390/electronics13204094': 'Harnessing FPGA Technology',
 '10.1109/IECON49645.2022.9968977': 'Power Saving Techniques for Wearable Devices',
 '10.3390/electronics14224532': 'Lightweight AI for Sensor Fault Monitoring',
 '10.2196/78098': 'Evaluating a Wearable-Based Pain Monitoring System',
 '10.3390/app152111569': 'OMES Open-Source Stethoscope',
 '10.1016/j.sbsr.2025.100876': 'Mitigating melanin-induced bias in pulse oximetry',
 '10.1007/978-3-031-93412-4_22': 'The Impact of Different Skin Colors on the Accuracy of Pulse Oximetry',
 '10.1056/NEJMc2029240': 'Racial Bias in Pulse Oximetry Measurement',
 '10.1109/TIT.2006.871582': 'Compressed Sensing',
 '10.1109/MSP.2007.914731': 'An Introduction to Compressive Sampling',
 '10.1038/s42256-021-00311-6': 'Machine learning and computation-enabled intelligent sensor design',
 '10.1016/j.dib.2025.111487': 'A multiwavelength photoplethysmography dataset with blood pressure labels',
}

for doi, label in dois.items():
    q = 'DOI:"%s"' % doi
    url = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search?' + urllib.parse.urlencode({'query': q, 'format': 'json', 'resultType': 'core', 'pageSize': '3'})
    try:
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        d = json.loads(urllib.request.urlopen(req, timeout=40).read().decode('utf-8'))
        hit = d.get('hitCount', 0)
        if hit and d.get('resultList', {}).get('result'):
            r = d['resultList']['result'][0]
            pmcid = r.get('pmcid', '-')
            title = r.get('title', '-')
            print(f"{doi}\tPMC:{pmcid}\tOA:{r.get('isOpenAccess')}\t{title[:80]}")
        else:
            print(f"{doi}\tNO-HIT\t\t{label}")
    except Exception as e:
        print(f"{doi}\tERROR\t{label}\t{e}")
    time.sleep(0.3)
