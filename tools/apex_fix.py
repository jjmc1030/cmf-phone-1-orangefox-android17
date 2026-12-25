"""Tetris Linux 6.1 recovery loop configuration for the pinned Fox revision."""
from hashlib import sha256
from pathlib import Path
import sys

def fixed(path):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != '2e11c03c6bb1925f4814bde2e0781ccde2850fc282157072d501364f6c5e5c96':
        raise ValueError('Review changed upstream APEX code before porting')
    s = raw.decode()
    start = s.index('\tsize_t device_no = 0;')
    end = s.index('bool twrpApex::Unmount()')
    return s[:start] + r'''	for (auto&& apexFile : apexFiles) {
		std::string fileToMount = unzipImage(apexFile);
		if (fileToMount.empty()) {
			LOGINFO("Skipping non-existent apex file: %s\n", apexFile.c_str());
			continue;
		}
		int num = ioctl(fd, LOOP_CTL_GET_FREE);
		if (num < 0) {
			LOGERR("No free APEX loop device: %s\n", strerror(errno));
			close(fd);
			return false;
		}
		std::string loop_device = LOOP_BLOCK_DEVICE_DIR "loop" + std::to_string(num);
		if (!TWFunc::Path_Exists(loop_device) &&
		    mknod(loop_device.c_str(), S_IFBLK | 0600, makedev(7, num)) != 0 && errno != EEXIST) {
			LOGERR("Unable to create %s: %s\n", loop_device.c_str(), strerror(errno));
			close(fd);
			return false;
		}
		if (!loadApexImage(fileToMount, num)) {
			close(fd);
			return false;
		}
	}
	close(fd);
	return true;
}

bool twrpApex::loadApexImage(std::string fileToMount, size_t loop_device_number) {
	int fd = open(fileToMount.c_str(), O_RDONLY | O_CLOEXEC);
	if (fd < 0) {
		LOGERR("Unable to open %s: %s\n", fileToMount.c_str(), strerror(errno));
		return false;
	}
	std::string loop_device = "/dev/block/loop" + std::to_string(loop_device_number);
	int loop_fd = open(loop_device.c_str(), O_RDONLY | O_CLOEXEC);
	if (loop_fd < 0) {
		LOGERR("Unable to open %s: %s\n", loop_device.c_str(), strerror(errno));
		close(fd);
		return false;
	}
	// The extracted file is the entire payload. Zero size limit uses its full length.
	struct loop_config cfg{};
	cfg.fd = fd;
	cfg.info.lo_flags = LO_FLAGS_READ_ONLY | LO_FLAGS_AUTOCLEAR;
	if (ioctl(loop_fd, LOOP_CONFIGURE, &cfg) < 0) {
		LOGERR("Cannot configure %s for %s: %s\n", loop_device.c_str(), fileToMount.c_str(), strerror(errno));
		close(fd);
		close(loop_fd);
		return false;
	}
	close(fd);

	std::string target = APEX_BASE + std::filesystem::path(fileToMount).stem().string();
	if (mkdir(target.c_str(), 0755) != 0 && errno != EEXIST) {
		LOGERR("Cannot create %s: %s\n", target.c_str(), strerror(errno));
		close(loop_fd);
		return false;
	}
	int ret = mount(loop_device.c_str(), target.c_str(), "ext4", MS_RDONLY | MS_NODEV | MS_NOSUID, nullptr);
	if (ret != 0)
		LOGERR("Cannot mount %s at %s: %s\n", loop_device.c_str(), target.c_str(), strerror(errno));
	// Keep the autoclearing device open until the mount holds its own reference.
	close(loop_fd);
	return ret == 0;
}

''' + s[end:]

if __name__ == '__main__':
    path = Path(sys.argv[1])
    path.write_text(fixed(path))
