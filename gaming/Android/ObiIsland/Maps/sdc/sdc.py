from os import chdir
from os.path import abspath, dirname
try:
	from cv2 import COLOR_BGR2GRAY, THRESH_BINARY_INV, boundingRect, cvtColor, findNonZero, imread, imwrite, threshold
except:
	COLOR_BGR2GRAY, THRESH_BINARY_INV, boundingRect, cvtColor, findNonZero, imread, imwrite, threshold = (None, ) * 8
try:
	chdir(abspath(dirname(__file__)))
except:
	pass
EXIT_SUCCESS = 0
EXIT_FAILURE = 1
EOF = (-1)


def crop(inputFilePath:str, outputFilePath:str, _padding:int = 30) -> bool|BaseException:
	try:
		originalImage = imread(inputFilePath)
		grayScaleImage = cvtColor(originalImage, COLOR_BGR2GRAY)
		_, destinationImage = threshold(grayScaleImage, 250, 255, THRESH_BINARY_INV)
		coordinates = findNonZero(destinationImage)
		if coordinates is not None:
			height, width = originalImage.shape[:2]
			x, y, w, h = boundingRect(coordinates)
			padding = _padding if isinstance(_padding, int) and _padding >= 0 else 5
			xLow = max(x - padding, 0)
			yLow = max(y - padding, 0)
			xHigh = min(x + w + padding, width)
			yHigh = min(y + h + padding, height)
			croppedImage = originalImage[yLow:yHigh, xLow:xHigh]
			imwrite(outputFilePath, croppedImage)
			return True
		else:
			return False
	except BaseException as e:
		return e

def main() -> int:
	inputFilePath = "sdc_15.png"
	outputFilePath = "sdc.png"
	returnValue = crop(inputFilePath, outputFilePath)
	if isinstance(returnValue, BaseException):
		print("Failed to crop {0} to {1} due to {2}. ".format(repr(inputFilePath), repr(outputFilePath), repr(returnValue)))
		errorLevel = EOF
	elif returnValue is True:
		print("Successfully crop {0} to {1}. ".format(repr(inputFilePath), repr(outputFilePath)))
		errorLevel = EXIT_SUCCESS
	else:
		print("Please check whether {0} is an empty image. ".format(repr(inputFilePath)))
		errorLevel = EXIT_FAILURE
	return errorLevel



if "__main__" == __name__:
	exit(main())